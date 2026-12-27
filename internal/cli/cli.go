package cli

import (
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/guard"
	"github.com/fahmi0812/SSRAM7A/internal/harness"
	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/mcp"
	"github.com/fahmi0812/SSRAM7A/internal/menu"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/router"
	"github.com/fahmi0812/SSRAM7A/internal/studio"
)

// Run is the unified CLI entry. args excludes argv[0].
func Run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printHelp(stdout)
		return 0
	}
	verb, rest := normalizeVerb(args[0], args[1:])
	if verb == "" {
		joined := strings.Join(args, " ")
		v, mode := router.RouteCommand(joined)
		if v == "" {
			fmt.Fprintf(stderr, "unknown command %q\n", args[0])
			printHelp(stderr)
			return 2
		}
		verb = v
		if mode != "" {
			rest = append([]string{mode}, rest...)
		} else {
			rest = args
		}
	}
	switch verb {
	case "start":
		return cmdStart(rest, stdout, stderr)
	case "make":
		return cmdMake(rest, stdout, stderr)
	case "trend":
		return cmdTrend(rest, stdout, stderr)
	case "check":
		return cmdCheck(rest, stdout, stderr)
	case "ship":
		return cmdShip(rest, stdout, stderr)
	case "update":
		return cmdUpdate(rest, stdout, stderr)
	case "install":
		return cmdInstall(rest, stdout, stderr)
	case "route":
		return cmdRoute(rest, stdout, stderr)
	case "pstack":
		return cmdPstack(rest, stdout, stderr)
	case "mcp":
		return cmdMCP(rest, stdout, stderr)
	case "help":
		printHelp(stdout)
		return 0
	default:
		fmt.Fprintf(stderr, "unknown command %q\n", verb)
		return 2
	}
}

func normalizeVerb(first string, rest []string) (string, []string) {
	s := strings.ToLower(strings.TrimSpace(first))
	s = strings.TrimPrefix(s, "/")
	switch s {
	case "start", "mulai":
		return "start", rest
	case "make", "buat":
		return "make", rest
	case "trend", "riset":
		return "trend", rest
	case "check", "cek":
		return "check", rest
	case "ship", "kirim":
		return "ship", rest
	case "update":
		return "update", rest
	case "install", "route", "pstack", "mcp", "help":
		return s, rest
	}
	return "", rest
}

func printHelp(w io.Writer) {
	fmt.Fprint(w, `ssram — SSRAM7A unified core

Commands:
  start   /mulai     Step 0 + 2-level menu
  make    /buat      ugc|komik|kartun|remake|clip|sosmed
  trend   /riset     tren|bedah|ide
  check   /cek       doctor + Muse budgets + pstack + studio
  ship    /kirim     export / deliver / backup
  update  /update    pull, rebuild, re-sync harnesses
  install --target <muse|antigravity|claude|cursor|codex|opencode|gemini|all> --pack <creator|dev|3d|trend|full>
  route   "<query>" [--pack <pack>] [--harness <name>] [--top <k>] [--json]
  pstack  <status|start|advance|verify|block>
  mcp     <list|status|install <name|all>|verify> [--manifest <path>]
`)
}

func openLedger() (*ledger.Store, error) {
	dir, err := paths.EnsureData()
	if err != nil {
		return nil, err
	}
	return ledger.Open(filepath.Join(dir, "ssram.db"))
}

func cmdStart(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("start", flag.ContinueOnError)
	fs.SetOutput(stderr)
	setup := fs.String("setup", "", "picture|text")
	code := fs.String("menu", "", "menu code 1A-6C")
	kontrol := fs.String("kontrol", "Auto", "Auto|Manual")
	intens := fs.String("intensitas", "Brutal", "Brutal|Cinematic|Subtle")
	trans := fs.String("transisi", "Panel Halus", "transition")
	pacing := fs.String("pacing", "Adem & Kebaca (2.0-3.5s)", "pacing")
	audio := fs.String("audio", "3-Layer Lengkap", "audio")
	prompt := fs.String("prompt", "", "run prompt")
	gas := fs.Bool("gas", false, "1-step pre-render approval")
	asJSON := fs.Bool("json", false, "JSON output")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	setupMode := "text"
	if *setup != "" {
		parsed, err := menu.ParseStep0(*setup)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 2
		}
		setupMode = parsed
	} else if fs.NArg() > 0 {
		parsed, err := menu.ParseStep0(fs.Arg(0))
		if err == nil {
			setupMode = parsed
		}
	}
	data, err := paths.EnsureData()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	previewDir := filepath.Join(data, "cache", "previews")
	if setupMode == "picture" {
		if _, err := menu.WritePreviewCards(previewDir); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
	}
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	prefs := ledger.Prefs{
		SetupMode:          setupMode,
		ImproveMode:        menu.NormalizeImprove("improve_mode", *kontrol),
		CinematicIntensity: menu.NormalizeImprove("cinematic_intensity", *intens),
		TransitionStyle:    menu.NormalizeImprove("transition_style", *trans),
		PacingStyle:        menu.NormalizeImprove("pacing_style", *pacing),
		AudioMode:          menu.NormalizeImprove("audio_mode", *audio),
	}
	if err := store.SavePrefs(prefs); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	menuCode := strings.ToUpper(strings.TrimSpace(*code))
	if menuCode == "" && fs.NArg() > 0 {
		if _, _, ok := menu.Lookup(fs.Arg(0)); ok {
			menuCode = strings.ToUpper(fs.Arg(0))
		}
	}
	text := menu.RenderText(setupMode, previewDir)
	summary := menu.PreRenderSummary(menuCode, *prompt)
	approved := *gas || strings.EqualFold(strings.TrimSpace(*prompt), "gas")
	if *gas {
		approved = true
	}
	payload := map[string]any{
		"setup_mode": setupMode,
		"menu":       menuCode,
		"prefs":      prefs,
		"approved":   approved,
		"previews":   previewDir,
	}
	_ = store.RecordRun("start", menuCode, fmt.Sprintf("%v", payload))
	if *asJSON {
		enc := json.NewEncoder(stdout)
		enc.SetIndent("", "  ")
		_ = enc.Encode(payload)
		return 0
	}
	fmt.Fprint(stdout, text)
	fmt.Fprint(stdout, summary)
	if approved {
		fmt.Fprintln(stdout, "gas diterima — pre-render disetujui.")
	}
	return 0
}

func cmdMake(args []string, stdout, stderr io.Writer) int {
	mode := ""
	promptParts := []string{}
	if len(args) > 0 {
		mode = strings.ToLower(strings.TrimPrefix(args[0], "/"))
		promptParts = args[1:]
	}
	switch mode {
	case "ugc", "iklan", "produk":
		mode = "ugc"
	case "komik", "comic", "manhwa":
		mode = "komik"
	case "kartun", "cartoon", "2d", "2.5d":
		mode = "kartun"
	case "remake", "viral":
		mode = "remake"
	case "clip", "clipper", "potong":
		mode = "clip"
	case "sosmed", "social":
		mode = "sosmed"
	case "":
		fmt.Fprintln(stderr, "usage: ssram make <ugc|komik|kartun|remake|clip|sosmed> [prompt]")
		return 2
	default:
		joined := strings.Join(args, " ")
		_, routed := router.RouteCommand(joined)
		if routed == "" {
			fmt.Fprintf(stderr, "unknown make mode %q\n", mode)
			return 2
		}
		mode = routed
		promptParts = args
	}
	prompt := strings.Join(promptParts, " ")
	out, code, err := studio.Make(mode, prompt, nil)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprint(stdout, out)
	if !strings.HasSuffix(out, "\n") {
		fmt.Fprintln(stdout)
	}
	return code
}

func cmdTrend(args []string, stdout, stderr io.Writer) int {
	mode := "tren"
	if len(args) > 0 {
		mode = strings.ToLower(strings.TrimPrefix(args[0], "/"))
	}
	switch mode {
	case "tren", "trend", "hari":
		mode = "tren"
	case "bedah", "formula":
		mode = "bedah"
	case "ide", "jadwal":
		mode = "ide"
	}
	payload := map[string]any{
		"status":   "READY",
		"phase":    4,
		"engine":   "TrendRadar",
		"mode":     mode,
		"formulas": []string{"F01", "F02", "F03", "F04", "F05", "F06", "F07", "F08", "F09", "F10", "F11", "F12"},
		"note":     "Phase 4 interface ready for TrendRadar integration. Studio trend sync remains available via engines/studio.",
	}
	if studio.Available() {
		if out, code, err := studio.Run("trend", "formulas", "--json"); err == nil && code == 0 {
			payload["studio_formulas"] = json.RawMessage(out)
		}
	}
	enc := json.NewEncoder(stdout)
	enc.SetIndent("", "  ")
	_ = enc.Encode(payload)
	return 0
}

func cmdCheck(args []string, stdout, stderr io.Writer) int {
	root := paths.Root()
	report := map[string]any{"ok": true}
	fail := func(key string, err error) {
		report["ok"] = false
		report[key] = err.Error()
	}

	store, err := openLedger()
	if err != nil {
		fail("ledger", err)
	} else {
		mode, jerr := store.JournalMode()
		report["ledger_wal"] = mode
		if jerr != nil {
			fail("ledger", jerr)
		}
		_ = store.Close()
	}

	if !studio.Available() {
		fail("studio", fmt.Errorf("engines/studio missing"))
	} else {
		out, code, derr := studio.Doctor()
		report["studio_doctor_exit"] = code
		report["studio_doctor"] = strings.TrimSpace(out)
		if derr != nil {
			fail("studio_doctor", derr)
		} else if code != 0 && !strings.Contains(out, `"status": "DEGRADED"`) && !strings.Contains(out, `"status":"DEGRADED"`) && !strings.Contains(out, "HEALTHY") {
			report["ok"] = false
		}
		rep := harness.ValidateMuseDir(studio.Home())
		report["studio_muse_budget"] = rep
		if !rep.OK {
			report["ok"] = false
		}
	}

	// If a Muse install dir is provided or the default test dir exists, validate it.
	museDir := os.Getenv("SSRAM_MUSE_DIR")
	if museDir == "" {
		if _, err := os.Stat("/tmp/ssram-muse-test/AGENTS.md"); err == nil {
			museDir = "/tmp/ssram-muse-test"
		}
	}
	if museDir != "" {
		rep := harness.ValidateMuseDir(museDir)
		report["muse_install_budget"] = rep
		if !rep.OK {
			report["ok"] = false
		}
	}

	catRep := guard.CheckCatalog(root)
	report["catalog"] = catRep
	if !catRep.OK {
		report["ok"] = false
	}
	if err := guard.CheckNoBinaries(root); err != nil {
		fail("binaries", err)
	} else {
		report["no_binaries"] = true
	}

	roles := pstack.MultiModelRoles("cursor")
	report["pstack_roles"] = roles
	report["pstack_muse_phases"] = pstack.Phases
	report["root"] = root

	enc := json.NewEncoder(stdout)
	enc.SetIndent("", "  ")
	_ = enc.Encode(report)
	if ok, _ := report["ok"].(bool); !ok {
		return 1
	}
	return 0
}

func cmdShip(args []string, stdout, stderr io.Writer) int {
	out, code, err := studio.Ship()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprint(stdout, out)
	return code
}

func cmdUpdate(args []string, stdout, stderr io.Writer) int {
	root := paths.Root()
	if os.Getenv("SSRAM_UPDATE_SKIP_GIT") == "" {
		cmd := exec.Command("git", "pull", "--ff-only")
		cmd.Dir = root
		cmd.Stdout = stdout
		cmd.Stderr = stderr
		_ = cmd.Run()
	}
	bin := filepath.Join(paths.DataDir(), "bin", "ssram")
	_ = os.MkdirAll(filepath.Dir(bin), 0o755)
	build := exec.Command("go", "build", "-o", bin, "./cmd/ssram")
	build.Dir = root
	build.Env = append(os.Environ(), "CGO_ENABLED=0")
	build.Stdout = stdout
	build.Stderr = stderr
	if err := build.Run(); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "rebuilt %s\n", bin)
	return 0
}

func cmdInstall(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("install", flag.ContinueOnError)
	fs.SetOutput(stderr)
	target := fs.String("target", "", "harness target")
	pack := fs.String("pack", "creator", "pack")
	dir := fs.String("dir", "", "install dir")
	profiles := fs.String("profiles-dir", "", "antigravity profiles dir")
	dry := fs.Bool("dry-run", false, "dry run")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *target == "" {
		fmt.Fprintln(stderr, "install requires --target")
		return 2
	}
	err := harness.Install(harness.Options{
		Root:        paths.Root(),
		Target:      *target,
		Pack:        *pack,
		Dir:         *dir,
		ProfilesDir: *profiles,
		DryRun:      *dry,
		Stdout:      stdout,
	})
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	return 0
}

func splitFlags(args []string) (flags []string, rest []string) {
	for i := 0; i < len(args); i++ {
		a := args[i]
		if strings.HasPrefix(a, "-") {
			flags = append(flags, a)
			if !strings.Contains(a, "=") && i+1 < len(args) && !strings.HasPrefix(args[i+1], "-") {
				// boolean flags have no value
				switch strings.TrimLeft(a, "-") {
				case "json", "dry-run", "gas":
				default:
					i++
					flags = append(flags, args[i])
				}
			}
			continue
		}
		rest = append(rest, a)
	}
	return flags, rest
}

func cmdRoute(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("route", flag.ContinueOnError)
	fs.SetOutput(stderr)
	pack := fs.String("pack", "", "pack filter")
	harnessName := fs.String("harness", "", "harness filter")
	top := fs.Int("top", 5, "top K")
	asJSON := fs.Bool("json", false, "JSON output")
	flags, rest := splitFlags(args)
	if err := fs.Parse(flags); err != nil {
		return 2
	}
	query := strings.Join(rest, " ")
	if query == "" {
		fmt.Fprintln(stderr, "usage: ssram route \"<query>\" [--pack <pack>] [--harness <name>] [--top <k>] [--json]")
		return 2
	}
	cat, err := router.LoadCatalog(router.DefaultCatalogPath(paths.Root()))
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	hits := cat.RouteFiltered(query, *pack, *harnessName, *top)
	if *asJSON {
		enc := json.NewEncoder(stdout)
		enc.SetIndent("", "  ")
		_ = enc.Encode(hits)
		return 0
	}
	if len(hits) == 0 {
		fmt.Fprintln(stdout, "no skills matched")
		return 0
	}
	for i, h := range hits {
		fmt.Fprintf(stdout, "%d. %s [%s] score=%.3f\n   %s\n", i+1, h.Skill.ID, h.Skill.Pack, h.Score, h.Skill.Description)
	}
	return 0
}

func cmdMCP(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram mcp <list|status|install <name|all>|verify> [--manifest <path>]")
		return 2
	}
	fs := flag.NewFlagSet("mcp", flag.ContinueOnError)
	fs.SetOutput(stderr)
	manifest := fs.String("manifest", "", "manifest path")
	flags, rest := splitFlags(args)
	if err := fs.Parse(flags); err != nil {
		return 2
	}
	if len(rest) == 0 {
		fmt.Fprintln(stderr, "usage: ssram mcp <list|status|install <name|all>|verify>")
		return 2
	}
	data, err := paths.EnsureData()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	man := *manifest
	if man == "" {
		man = filepath.Join(paths.Root(), "registry", "mcp_manifest.json")
	}
	client := &mcp.Client{ManifestPath: man, DataDir: data}
	enc := json.NewEncoder(stdout)
	enc.SetIndent("", "  ")
	switch rest[0] {
	case "list":
		list, err := client.List()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		_ = enc.Encode(list)
		return 0
	case "status":
		st, err := client.Status()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		_ = enc.Encode(st)
		return 0
	case "verify":
		st, err := client.Verify()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		_ = enc.Encode(st)
		for _, s := range st {
			if !s.Installed {
				return 1
			}
		}
		return 0
	case "install":
		if len(rest) < 2 {
			fmt.Fprintln(stderr, "usage: ssram mcp install <name|all>")
			return 2
		}
		if rest[1] == "all" {
			st, err := client.InstallAll()
			if err != nil {
				fmt.Fprintln(stderr, err)
				return 1
			}
			_ = enc.Encode(st)
			return 0
		}
		st, err := client.Install(rest[1])
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		_ = enc.Encode(st)
		return 0
	default:
		fmt.Fprintf(stderr, "unknown mcp action %q\n", rest[0])
		return 2
	}
}

func cmdPstack(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram pstack <status|start|advance|verify|block>")
		return 2
	}
	fs := flag.NewFlagSet("pstack", flag.ContinueOnError)
	fs.SetOutput(stderr)
	runID := fs.String("run", "default", "run id")
	harnessName := fs.String("harness", "muse", "harness")
	evidence := fs.String("evidence", "", "evidence")
	if err := fs.Parse(args[1:]); err != nil {
		return 2
	}
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	eng := &pstack.Engine{Store: store}
	var cp ledger.Checkpoint
	switch args[0] {
	case "start":
		cp, err = eng.Start(*runID, *harnessName)
	case "status":
		if pstack.IsSingleModel(*harnessName) {
			cp, err = eng.Status(*runID)
			if err != nil {
				fmt.Fprintf(stdout, "no checkpoint for %s\n", *runID)
				roles, _ := json.MarshalIndent(pstack.MultiModelRoles(*harnessName), "", "  ")
				fmt.Fprintln(stdout, string(roles))
				return 0
			}
		} else {
			roles, _ := json.MarshalIndent(map[string]any{
				"tier":  "multi-model",
				"roles": pstack.MultiModelRoles(*harnessName),
			}, "", "  ")
			fmt.Fprintln(stdout, string(roles))
			return 0
		}
	case "advance":
		cp, err = eng.Advance(*runID, *evidence)
	case "verify":
		cp, err = eng.Verify(*runID, *evidence)
	case "block":
		cp, err = eng.Block(*runID, *evidence)
	default:
		fmt.Fprintf(stderr, "unknown pstack action %q\n", args[0])
		return 2
	}
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	enc := json.NewEncoder(stdout)
	enc.SetIndent("", "  ")
	_ = enc.Encode(cp)
	if args[0] == "status" {
		if stopErr := pstack.CanStop(cp); stopErr != nil {
			fmt.Fprintln(stderr, stopErr.Error())
		}
	}
	return 0
}
