package brain

import (
	"encoding/json"
	"fmt"
	"io"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

// CLI handles `ssram brain ...`.
func CLI(store *ledger.Store, args []string, stdout, stderr io.Writer) int {
	if store == nil {
		fmt.Fprintln(stderr, "ledger required")
		return 1
	}
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram brain seed <visual|text|idea> [--only <axis>] [--keep axis=value] | move <add|show> | check <text> | refresh")
		return 2
	}
	switch strings.ToLower(args[0]) {
	case "seed":
		return cmdSeed(store, args[1:], stdout, stderr)
	case "move":
		return cmdMove(store, args[1:], stdout, stderr)
	case "check":
		return cmdCheck(store, args[1:], stdout, stderr)
	case "refresh":
		fmt.Fprintln(stderr, "refresh requires trend items; use Engine.Refresh")
		return 2
	default:
		fmt.Fprintf(stderr, "unknown brain action %q\n", args[0])
		return 2
	}
}

func cmdSeed(store *ledger.Store, args []string, stdout, stderr io.Writer) int {
	kind := "visual"
	only := ""
	var keeps []string
	asJSON := false
	rest := []string{}
	for i := 0; i < len(args); i++ {
		a := args[i]
		switch {
		case a == "--json":
			asJSON = true
		case a == "--only" && i+1 < len(args):
			only = args[i+1]
			i++
		case strings.HasPrefix(a, "--only="):
			only = strings.TrimPrefix(a, "--only=")
		case a == "--keep" && i+1 < len(args):
			keeps = append(keeps, args[i+1])
			i++
		case strings.HasPrefix(a, "--keep="):
			keeps = append(keeps, strings.TrimPrefix(a, "--keep="))
		case strings.HasPrefix(a, "-"):
			fmt.Fprintf(stderr, "unknown flag %s\n", a)
			return 2
		default:
			rest = append(rest, a)
		}
	}
	if len(rest) > 0 {
		kind = rest[0]
	}
	keep, err := ParseKeep(keeps)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 2
	}
	seed, err := Roll(store, SeedOptions{Kind: kind, Only: only, Keep: keep})
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if asJSON {
		enc := json.NewEncoder(stdout)
		enc.SetIndent("", "  ")
		_ = enc.Encode(seed)
		return 0
	}
	fmt.Fprintf(stdout, "kind: %s\n", seed.Kind)
	for _, axis := range kindAxes(seed.Kind) {
		if v := seed.Axes[axis]; v != "" {
			fmt.Fprintf(stdout, "%s: %s\n", axis, v)
		}
	}
	return 0
}

func cmdMove(store *ledger.Store, args []string, stdout, stderr io.Writer) int {
	action := "show"
	rest := args
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		action = strings.ToLower(args[0])
		rest = args[1:]
	}
	switch action {
	case "show":
		moves, err := store.RecentCreativeMoves(12)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if len(moves) == 0 {
			fmt.Fprintln(stdout, "no moves saved yet")
			return 0
		}
		for _, m := range moves {
			fmt.Fprintf(stdout, "%s  [%s] avoided=%s | %s\n", m.CreatedAt, m.Mode, m.DefaultAvoided, m.MoveSummary)
		}
		return 0
	case "add":
		mode, avoided, summary, opening, reason, runID := "make", "", "", "", "", ""
		var text []string
		for i := 0; i < len(rest); i++ {
			a := rest[i]
			take := func(dst *string) {
				if i+1 < len(rest) {
					*dst = rest[i+1]
					i++
				}
			}
			switch a {
			case "--mode":
				take(&mode)
			case "--default-avoided":
				take(&avoided)
			case "--move":
				take(&summary)
			case "--opening":
				take(&opening)
			case "--reason":
				take(&reason)
			case "--run":
				take(&runID)
			default:
				text = append(text, a)
			}
		}
		if summary == "" {
			summary = strings.TrimSpace(strings.Join(text, " "))
		}
		if opening == "" {
			opening = summary
		}
		res := ValidateCreativeMove(store, avoided, summary, opening, summary)
		if !res.OK {
			fmt.Fprintf(stderr, "%s: %s\n", res.Gate, strings.Join(res.Issues, "; "))
			return 1
		}
		id, err := store.SaveCreativeMove(ledger.CreativeMove{
			Mode: mode, DefaultAvoided: avoided, MoveSummary: summary, OpeningHook: opening, Reason: reason, RunID: runID,
		})
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		fmt.Fprintf(stdout, "saved move %d: %s\n", id, summary)
		return 0
	default:
		fmt.Fprintln(stderr, "usage: ssram brain move <add|show>")
		return 2
	}
}

func cmdCheck(store *ledger.Store, args []string, stdout, stderr io.Writer) int {
	text := strings.TrimSpace(strings.Join(args, " "))
	res := CheckText(text)
	if store != nil && res.OK {
		rep := CheckRepetition(store, text, text)
		if !rep.OK {
			res = rep
		}
	}
	enc := json.NewEncoder(stdout)
	enc.SetIndent("", "  ")
	_ = enc.Encode(res)
	if !res.OK {
		return 1
	}
	return 0
}

// PreRenderLines returns Default avoided + Fresh angle for /buat and /mulai.
func PreRenderLines(store *ledger.Store, prompt, runID string) (avoided, angle string, seed Seed) {
	seed, _ = Roll(store, SeedOptions{Kind: "idea", RunID: runID})
	avoided = "the first safe summary of: " + strings.TrimSpace(prompt)
	if strings.TrimSpace(prompt) == "" {
		avoided = "the first generic hook any creator would open with"
	}
	if len(avoided) < 12 {
		avoided = avoided + " — rewrite until specific"
	}
	angle = seed.AngleLine()
	return avoided, angle, seed
}
