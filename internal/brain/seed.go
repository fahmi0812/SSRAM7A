package brain

import (
	"crypto/rand"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
)

const recentSeedWindow = 12

// Seed is one multi-axis creative starting point.
type Seed struct {
	Kind    string            `json:"kind"`
	Axes    map[string]string `json:"axes"`
	Anchor  string            `json:"anchor"`
	Setting string            `json:"setting"`
	Region  string            `json:"region"`
}

// SeedOptions control --only and --keep.
type SeedOptions struct {
	Kind  string
	Only  string
	Keep  map[string]string
	RunID string
	NoLog bool
}

type userPools struct {
	Method     []string            `json:"method"`
	Color      []string            `json:"color"`
	Layout     []string            `json:"layout"`
	Type       []string            `json:"type"`
	Voice      []string            `json:"voice"`
	Entry      []string            `json:"entry"`
	Register   []string            `json:"register"`
	Verb       []string            `json:"verb"`
	Constraint []string            `json:"constraint"`
	Scale      []string            `json:"scale"`
	Pressure   []string            `json:"pressure"`
	Anchor     []string            `json:"anchor"`
	Setting    []string            `json:"setting"`
	Region     []string            `json:"region"`
	Extra      map[string][]string `json:"-"`
}

func cryptoIndex(n int) int {
	if n <= 1 {
		return 0
	}
	var b [8]byte
	if _, err := rand.Read(b[:]); err != nil {
		return 0
	}
	return int(binary.BigEndian.Uint64(b[:]) % uint64(n))
}

func pick(items []string, avoid []string) string {
	if len(items) == 0 {
		return ""
	}
	blocked := map[string]struct{}{}
	for _, v := range avoid {
		blocked[strings.ToLower(v)] = struct{}{}
	}
	var fresh []string
	for _, it := range items {
		if _, ok := blocked[strings.ToLower(it)]; !ok {
			fresh = append(fresh, it)
		}
	}
	pool := fresh
	if len(pool) == 0 {
		pool = items
	}
	return pool[cryptoIndex(len(pool))]
}

func mergeUnique(base []string, extra ...[]string) []string {
	seen := map[string]struct{}{}
	var out []string
	add := func(v string) {
		v = strings.TrimSpace(v)
		if v == "" {
			return
		}
		key := strings.ToLower(v)
		if _, ok := seen[key]; ok {
			return
		}
		seen[key] = struct{}{}
		out = append(out, v)
	}
	for _, v := range base {
		add(v)
	}
	for _, group := range extra {
		for _, v := range group {
			add(v)
		}
	}
	return out
}

func loadUserPools() userPools {
	var p userPools
	path := filepath.Join(paths.DataDir(), "brain", "pools.json")
	raw, err := os.ReadFile(path)
	if err != nil {
		return p
	}
	_ = json.Unmarshal(raw, &p)
	return p
}

func liveValues(store *ledger.Store, category string) []string {
	if store == nil {
		return nil
	}
	atoms, err := store.LiveFreshAtoms(category)
	if err != nil {
		return nil
	}
	var out []string
	for _, a := range atoms {
		out = append(out, a.Value)
	}
	return out
}

func axisPool(store *ledger.Store, axis string) []string {
	user := loadUserPools()
	switch axis {
	case "method":
		return mergeUnique(allMethods(), user.Method, liveValues(store, "angle"))
	case "color":
		return mergeUnique(visualPools["color"], user.Color)
	case "layout":
		return mergeUnique(visualPools["layout"], user.Layout)
	case "type":
		return mergeUnique(visualPools["type"], user.Type)
	case "voice":
		return mergeUnique(textPools["voice"], user.Voice)
	case "entry":
		return mergeUnique(textPools["entry"], user.Entry)
	case "register":
		return mergeUnique(textPools["register"], user.Register)
	case "verb":
		return mergeUnique(ideaPools["verb"], user.Verb, liveValues(store, "idiom"))
	case "constraint":
		return mergeUnique(ideaPools["constraint"], user.Constraint)
	case "scale":
		return mergeUnique(ideaPools["scale"], user.Scale)
	case "pressure":
		return mergeUnique(ideaPools["pressure"], user.Pressure)
	case "anchor":
		return mergeUnique(builtinAnchors, user.Anchor, liveValues(store, "noun"))
	case "setting":
		return mergeUnique(builtinSettings, user.Setting, liveValues(store, "setting"))
	case "region":
		return mergeUnique(builtinRegions, user.Region)
	}
	return nil
}

func kindAxes(kind string) []string {
	switch kind {
	case "visual":
		return []string{"method", "color", "layout", "type", "verb", "scale", "anchor", "setting", "region"}
	case "text":
		return []string{"voice", "entry", "register", "anchor", "setting", "region"}
	case "idea":
		return []string{"verb", "constraint", "scale", "pressure", "anchor", "setting", "region"}
	}
	return nil
}

func clashes(axes map[string]string) bool {
	if axes["layout"] == "the text is the image" && (axes["type"] == "no type at all if allowed" || axes["type"] == "only small type") {
		return true
	}
	if axes["anchor"] == "no single object, only type" && axes["type"] == "no type at all if allowed" {
		return true
	}
	if axes["type"] == "one giant word" && axes["layout"] == "subject tiny in a large empty field" {
		return true
	}
	m := axes["method"]
	if m == "" {
		return false
	}
	if _, fixed := fixedColorMethods[m]; fixed {
		return axes["color"] != "the method's own colors"
	}
	if axes["color"] == "the method's own colors" {
		return true
	}
	return axes["color"] == "the colors of a machine screen" && familyOf(m) != "screen and machine"
}

func recentAvoid(store *ledger.Store, axis string) []string {
	if store == nil {
		return nil
	}
	vals, err := store.RecentAxisValues(axis, recentSeedWindow)
	if err != nil {
		return nil
	}
	return vals
}

func rollOnce(store *ledger.Store, kind string, keep map[string]string, only string) map[string]string {
	out := map[string]string{}
	axes := kindAxes(kind)
	for _, axis := range axes {
		if v, ok := keep[axis]; ok && v != "" {
			out[axis] = v
			continue
		}
		if only != "" && axis != only && !(only == "method" && axis == "color") {
			continue
		}
		pool := axisPool(store, axis)
		if axis == "anchor" && kind == "visual" && cryptoIndex(2) == 0 {
			pool = mergeUnique(pool, noAnchor)
		}
		out[axis] = pick(pool, recentAvoid(store, axis))
	}
	for k, v := range keep {
		if v != "" {
			out[k] = v
		}
	}
	if method := out["method"]; method != "" {
		if _, fixed := fixedColorMethods[method]; fixed {
			if _, kept := keep["color"]; !kept {
				out["color"] = "the method's own colors"
			}
		}
	}
	return out
}

// Roll draws a non-repeating seed and optionally logs it.
func Roll(store *ledger.Store, opt SeedOptions) (Seed, error) {
	kind := strings.ToLower(strings.TrimSpace(opt.Kind))
	if kind == "" {
		kind = "visual"
	}
	if kindAxes(kind) == nil {
		return Seed{}, fmt.Errorf("kind must be visual|text|idea")
	}
	keep := map[string]string{}
	for k, v := range opt.Keep {
		keep[strings.TrimSpace(k)] = strings.TrimSpace(v)
	}
	only := strings.TrimSpace(opt.Only)
	if only != "" {
		ok := false
		for _, axis := range kindAxes(kind) {
			if axis == only {
				ok = true
				break
			}
		}
		if !ok {
			return Seed{}, fmt.Errorf("no axis %q for %s", only, kind)
		}
		delete(keep, only)
	}
	var axes map[string]string
	for i := 0; i < 200; i++ {
		axes = rollOnce(store, kind, keep, only)
		if !clashes(axes) {
			break
		}
	}
	if clashes(axes) {
		return Seed{}, fmt.Errorf("kept axes clash; keep fewer")
	}
	seed := Seed{
		Kind:    kind,
		Axes:    axes,
		Anchor:  axes["anchor"],
		Setting: axes["setting"],
		Region:  axes["region"],
	}
	if store != nil && !opt.NoLog {
		_, err := store.SaveCreativeSeed(ledger.CreativeSeed{
			Kind: kind, Axes: axes, Anchor: seed.Anchor, Setting: seed.Setting, Region: seed.Region, RunID: opt.RunID,
		})
		if err != nil {
			return seed, err
		}
	}
	return seed, nil
}

// ParseKeep parses repeated axis=value flags.
func ParseKeep(items []string) (map[string]string, error) {
	out := map[string]string{}
	for _, item := range items {
		k, v, ok := strings.Cut(item, "=")
		if !ok || strings.TrimSpace(k) == "" || strings.TrimSpace(v) == "" {
			return nil, fmt.Errorf("--keep needs axis=value, got %q", item)
		}
		out[strings.TrimSpace(k)] = strings.TrimSpace(v)
	}
	return out, nil
}

// AngleLine is a compact fresh-angle summary for pre-render.
func (s Seed) AngleLine() string {
	parts := []string{s.Kind}
	for _, axis := range kindAxes(s.Kind) {
		if v := s.Axes[axis]; v != "" {
			parts = append(parts, axis+"="+v)
		}
	}
	return strings.Join(parts, " · ")
}
