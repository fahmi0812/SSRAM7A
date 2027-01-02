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
	"time"

	"github.com/fahmi0812/SSRAM7A/internal/aivideo"
	"github.com/fahmi0812/SSRAM7A/internal/brain"
	"github.com/fahmi0812/SSRAM7A/internal/comic"
	"github.com/fahmi0812/SSRAM7A/internal/guard"
	"github.com/fahmi0812/SSRAM7A/internal/harness"
	"github.com/fahmi0812/SSRAM7A/internal/htmlmotion"
	"github.com/fahmi0812/SSRAM7A/internal/ledger"
	"github.com/fahmi0812/SSRAM7A/internal/mcp"
	"github.com/fahmi0812/SSRAM7A/internal/menu"
	"github.com/fahmi0812/SSRAM7A/internal/microdrama"
	"github.com/fahmi0812/SSRAM7A/internal/motion"
	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/internal/pipeline"
	"github.com/fahmi0812/SSRAM7A/internal/presets"
	"github.com/fahmi0812/SSRAM7A/internal/pstack"
	"github.com/fahmi0812/SSRAM7A/internal/render"
	"github.com/fahmi0812/SSRAM7A/internal/router"
	"github.com/fahmi0812/SSRAM7A/internal/setup"
	"github.com/fahmi0812/SSRAM7A/internal/studio"
	"github.com/fahmi0812/SSRAM7A/internal/trend"
)

// Run is the unified CLI entry. args excludes argv[0].
func Run(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		printHelp(stdout)
		return 0
	}
	switch strings.ToLower(strings.TrimSpace(args[0])) {
	case "--help", "-h", "-help", "help":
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
	case "motion":
		return cmdMotion(rest, stdout, stderr)
	case "comic":
		return cmdComic(rest, stdout, stderr)
	case "render":
		return cmdRender(rest, stdout, stderr)
	case "decompile":
		return cmdDecompile(rest, stdout, stderr)
	case "fetch-ref":
		return cmdFetchRef(rest, stdout, stderr)
	case "story-plan":
		return cmdStoryPlan(rest, stdout, stderr)
	case "brain":
		return cmdBrain(rest, stdout, stderr)
	case "drama":
		return cmdDrama(rest, stdout, stderr)
	case "preset":
		return cmdPreset(rest, stdout, stderr)
	case "setup":
		return cmdSetup(rest, stdout, stderr)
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
	case "install", "route", "pstack", "mcp", "motion", "comic", "render", "decompile", "fetch-ref", "story-plan", "brain", "drama", "preset", "setup", "help":
		return s, rest
	}
	return "", rest
}

func printHelp(w io.Writer) {
	fmt.Fprint(w, `ssram — SSRAM7A unified core

Commands:
  start   /mulai     Step 0 + 2-level menu
  make    /buat      ugc|komik|kartun|remake|clip|sosmed
  trend   /riset     today|bedah|ide|serve [--pipeline]
  check   /cek       doctor + Muse budgets + pstack + studio
  ship    /kirim     export / deliver / backup
  update  /update    pull, rebuild, re-sync installed harnesses
  install --target|--harness <muse|antigravity|claude|cursor|codex|opencode|gemini|grokbot|upcomputer|all> --pack <creator|dev|3d|trend|full>
  route   "<query>" [--pack <pack>] [--harness <name>] [--top <k>] [--json]
  pstack  <status|start|advance|verify|block>
  mcp     <list|status|install <name|all>|verify> [--manifest <path>]
  motion  <lint|render|props>
  comic   <validate|prompts|placeholders|build|convert|check> --project <dir> [--style color|bw_line|manga_tone] [--json]
  render  --mode <komik|ugc|remake|clip|kartun> --project <dir> [--engine <ai-video|html-motion|motion-2d|photo-motion>] [--provider <elevenlabs|google-omni|google-veo|google-flow-free|google-browser>] [--browser-app <google-flow|google-vids>] [--browser-target <extension|vm>] [--browser-finish <hybrid|full-vids>] [--style <vox|kurzgesagt|fern|3b1b|launch>] [--combo <id>] [--look <id>] [--upscale 2k] [--loudnorm] [--run <id>] [--output <mp4>] [--audio <path>] [--ambience <path>] [--bgm <path>] [--subtitles <srt|ass>] [--word-timings <json|vtt|srt>] [--tighten-voice] [--procedural-bgm <lofi|tech|cinematic|upbeat>] [--bgm-bpm <int>] [--reference-audio <wav>] [--audio-mode <reference_audio|sync_for_platform|original_3layer>] [--source-url <url>] [--audio-title <title>] [--allow-placeholder-audio] [--pipeline] [--pick <id>] [--json]
  decompile <video> [--out <dir>] [--mode remake]
  fetch-ref <url|local_video> [--out <dir>] [--silent-motion-ref]
  story-plan --word-timings <json|srt|vtt|ass> [--out <dir>] [--product <sku>] [--subtheme <name>] [--aspect 9:16] [--json]
  brain   seed <visual|text|idea> [--only <axis>] [--keep axis=value] | move <add|show> | check <text> | refresh
  drama   lint <episode.json> [--json] | init <dir> [--brand studiozxz]
  preset  list [--layer looks|cameras|lighting|transitions|combos] [--genre <g>] [--json] | show <id> [--json] | suggest --genre <g> [--avoid <id1,id2>] [--json]
  setup   <project_dir> [--name <project_name>] [--archetype <microdrama|virtual-ip|story-commerce>] [--targets <1|2-9|nama,...>] [--json]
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
	remakeAudio := fs.String("remake-audio", "Audio Baru 3-Layer Original (original_3layer)", "reference_audio|sync_for_platform|original_3layer")
	visual := fs.String("visual-layer", "Standard", "Standard|ply2d|Visualize")
	cameraStyle := fs.String("camera-style", "Standard", "Standard|OneTake Continuous")
	visualStyle := fs.String("visual-style", "Clean Vector", "Clean Vector|Hand-Drawn Whiteboard|2.5D Sprite-Stack (ply2d)")
	engine := fs.String("engine", "", "ai-video|html-motion|motion-2d|photo-motion")
	provider := fs.String("provider", "", "elevenlabs|google-omni|google-veo|google-flow-free|google-browser")
	browserApp := fs.String("browser-app", "", "google-flow|google-vids")
	browserTarget := fs.String("browser-target", "", "extension|vm")
	browserFinish := fs.String("browser-finish", "", "hybrid|full-vids")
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
		RemakeAudio:        menu.NormalizeImprove("remake_audio", *remakeAudio),
		VisualLayer:        menu.NormalizeImprove("visual_layer", *visual),
		CameraStyle:        menu.NormalizeImprove("camera_style", *cameraStyle),
		VisualStyle:        menu.NormalizeImprove("visual_style", *visualStyle),
	}
	if err := store.SavePrefs(prefs); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	resolvedEngine := startEngine(*engine)
	resolvedProvider := ""
	costClass := ""
	var browserOpt aivideo.BrowserOptions
	if strings.TrimSpace(*provider) != "" {
		p, perr := aivideo.ParseProvider(*provider)
		if perr != nil {
			fmt.Fprintln(stderr, perr)
			return 2
		}
		resolvedProvider = p.ID
		costClass = p.CostClass
		if resolvedEngine == "" {
			resolvedEngine = "ai-video"
		}
	} else if resolvedEngine == "ai-video" {
		p, _ := aivideo.ParseProvider("elevenlabs")
		resolvedProvider = p.ID
		costClass = p.CostClass
	} else if resolvedEngine != "" {
		costClass = aivideo.CostGratisLokal
	}
	if resolvedProvider == "google-browser" {
		opt, berr := aivideo.ResolveBrowserOptions(*browserApp, *browserTarget, *browserFinish)
		if berr != nil {
			fmt.Fprintln(stderr, berr)
			return 2
		}
		browserOpt = opt
	} else if strings.TrimSpace(*browserApp) != "" || strings.TrimSpace(*browserTarget) != "" || strings.TrimSpace(*browserFinish) != "" {
		fmt.Fprintln(stderr, "--browser-app/--browser-target/--browser-finish require --provider google-browser")
		return 2
	}
	menuCode := strings.ToUpper(strings.TrimSpace(*code))
	if menuCode == "" && fs.NArg() > 0 {
		if _, _, ok := menu.Lookup(fs.Arg(0)); ok {
			menuCode = strings.ToUpper(fs.Arg(0))
		}
	}
	text := menu.RenderText(setupMode, previewDir)
	avoided, angle, _ := brain.PreRenderLines(store, *prompt, "start-"+menuCode)
	summary := menu.PreRenderSummaryRun(menuCode, *prompt, avoided, angle, resolvedEngine, resolvedProvider, browserOpt.App, browserOpt.Target, browserOpt.Finish)
	_ = store.RegisterCreativeRun("start-"+menuCode, menu.MakeModeFor(menuCode))
	approved := *gas || strings.EqualFold(strings.TrimSpace(*prompt), "gas")
	if *gas {
		approved = true
	}
	payload := map[string]any{
		"setup_mode":      setupMode,
		"menu":            menuCode,
		"prefs":           prefs,
		"approved":        approved,
		"previews":        previewDir,
		"default_avoided": avoided,
		"fresh_angle":     angle,
		"engine":          resolvedEngine,
		"engines":         []string{"ai-video", "html-motion", "motion-2d", "photo-motion"},
		"provider":        resolvedProvider,
		"providers":       aivideo.ProviderIDs(),
		"cost_class":      costClass,
		"cost_classes":    aivideo.CostClasses(),
		"browser_app":     browserOpt.App,
		"browser_target":  browserOpt.Target,
		"browser_finish":  browserOpt.Finish,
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
	if resolvedEngine == "ai-video" || resolvedProvider != "" {
		fmt.Fprint(stdout, aivideo.CostBanner())
		if costClass != "" {
			fmt.Fprintf(stdout, "Selected cost class: %s", costClass)
			if resolvedProvider != "" {
				fmt.Fprintf(stdout, " (provider %s)", resolvedProvider)
			}
			fmt.Fprintln(stdout)
		}
		if resolvedProvider == "google-browser" {
			fmt.Fprint(stdout, aivideo.BrowserBanner(browserOpt))
		}
	}
	if approved {
		fmt.Fprintln(stdout, "gas diterima — pre-render disetujui.")
	}
	return 0
}

func cmdMake(args []string, stdout, stderr io.Writer) int {
	fromTrend := ""
	kartunOpt := motion.Options{Preview: true}
	filtered := make([]string, 0, len(args))
	for i := 0; i < len(args); i++ {
		a := args[i]
		take := func(dst *string) bool {
			if i+1 < len(args) {
				*dst = args[i+1]
				i++
				return true
			}
			return false
		}
		switch {
		case a == "--from-trend":
			_ = take(&fromTrend)
			continue
		case strings.HasPrefix(a, "--from-trend="):
			fromTrend = strings.TrimPrefix(a, "--from-trend=")
			continue
		case a == "--submode":
			_ = take(&kartunOpt.Submode)
			continue
		case strings.HasPrefix(a, "--submode="):
			kartunOpt.Submode = strings.TrimPrefix(a, "--submode=")
			continue
		case a == "--improve":
			_ = take(&kartunOpt.Improve)
			continue
		case strings.HasPrefix(a, "--improve="):
			kartunOpt.Improve = strings.TrimPrefix(a, "--improve=")
			continue
		case a == "--intensity":
			_ = take(&kartunOpt.Intensity)
			continue
		case strings.HasPrefix(a, "--intensity="):
			kartunOpt.Intensity = strings.TrimPrefix(a, "--intensity=")
			continue
		case a == "--transition":
			_ = take(&kartunOpt.Transition)
			continue
		case strings.HasPrefix(a, "--transition="):
			kartunOpt.Transition = strings.TrimPrefix(a, "--transition=")
			continue
		case a == "--pacing":
			_ = take(&kartunOpt.Pacing)
			continue
		case strings.HasPrefix(a, "--pacing="):
			kartunOpt.Pacing = strings.TrimPrefix(a, "--pacing=")
			continue
		case a == "--audio":
			_ = take(&kartunOpt.Audio)
			continue
		case strings.HasPrefix(a, "--audio="):
			kartunOpt.Audio = strings.TrimPrefix(a, "--audio=")
			continue
		case a == "--visual-layer":
			_ = take(&kartunOpt.VisualLayer)
			continue
		case strings.HasPrefix(a, "--visual-layer="):
			kartunOpt.VisualLayer = strings.TrimPrefix(a, "--visual-layer=")
			continue
		case a == "--preview-only":
			kartunOpt.Preview = true
			kartunOpt.Render = false
			continue
		case a == "--render":
			kartunOpt.Render = true
			kartunOpt.Preview = false
			continue
		case a == "--out":
			_ = take(&kartunOpt.OutDir)
			continue
		case strings.HasPrefix(a, "--out="):
			kartunOpt.OutDir = strings.TrimPrefix(a, "--out=")
			continue
		}
		filtered = append(filtered, a)
	}
	args = filtered
	var handoff *trend.Handoff
	if fromTrend != "" {
		store, err := openLedger()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		eng, err := trend.Open(paths.Root(), store)
		if err != nil {
			_ = store.Close()
			fmt.Fprintln(stderr, err)
			return 1
		}
		h, err := eng.LoadHandoff(fromTrend)
		if err != nil {
			_ = store.Close()
			fmt.Fprintln(stderr, err)
			return 1
		}
		handoff = &h
		_ = eng.Store.MarkHandoffConsumed(h.ID)
		_ = store.Close()
	}
	mode := ""
	promptParts := []string{}
	if len(args) > 0 {
		mode = strings.ToLower(strings.TrimPrefix(args[0], "/"))
		promptParts = args[1:]
	}
	if mode == "" && handoff != nil {
		mode = handoff.Mode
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
		fmt.Fprintln(stderr, "usage: ssram make <ugc|komik|kartun|remake|clip|sosmed> [prompt] [--from-trend <id>]")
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
	if handoff != nil {
		brief := fmt.Sprintf("from-trend %s | menu %s | formula %s | preset %s | topic %s | shots %s",
			handoff.ID, handoff.MenuCode, handoff.HookFormula, handoff.Preset, handoff.Topic, handoff.ShotBrief)
		if prompt == "" {
			prompt = brief
		} else {
			prompt = brief + " | " + prompt
		}
		if mode == "" {
			mode = handoff.Mode
		}
	}
	storeMake, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	avoided, angle, seed := brain.PreRenderLines(storeMake, prompt, "make-"+mode)
	_ = storeMake.RegisterCreativeRun("make-"+mode, mode)
	if prefs, perr := storeMake.LoadPrefs(); perr == nil {
		if kartunOpt.VisualLayer == "" {
			kartunOpt.VisualLayer = prefs.VisualLayer
		}
		if kartunOpt.VisualStyle == "" {
			kartunOpt.VisualStyle = prefs.VisualStyle
		}
		if kartunOpt.CameraStyle == "" {
			kartunOpt.CameraStyle = prefs.CameraStyle
		}
	}
	_ = storeMake.Close()
	if mode == "kartun" {
		kartunOpt.Prompt = prompt
		if handoff != nil {
			kartunOpt.FromTrend = handoff.ID
			if kartunOpt.Submode == "" && handoff.MenuCode != "" {
				kartunOpt.Submode = handoff.MenuCode
			}
		}
		if kartunOpt.Submode == "" {
			kartunOpt.Submode = "3A"
		}
		payload, code, err := motion.Kartun(kartunOpt)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		payload["default_avoided"] = avoided
		payload["fresh_angle"] = angle
		payload["brain_seed"] = seed
		_ = encodeJSON(stdout, payload)
		return code
	}
	fmt.Fprintf(stdout, "Default avoided: %s\nFresh angle/seed: %s\nKetik gas setelah ringkasan.\n", avoided, angle)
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
	mode := "today"
	rest := args
	if len(args) > 0 && !strings.HasPrefix(args[0], "-") {
		mode = strings.ToLower(strings.TrimPrefix(args[0], "/"))
		rest = args[1:]
	}
	switch mode {
	case "tren", "trend", "hari", "today", "6a", "fetch":
		mode = "today"
	case "bedah", "formula", "6b":
		mode = "bedah"
	case "ide", "jadwal", "6c":
		mode = "ide"
	case "serve":
		mode = "serve"
	}

	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	eng, err := trend.Open(paths.Root(), store)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}

	switch mode {
	case "today":
		fs := flag.NewFlagSet("trend today", flag.ContinueOnError)
		fs.SetOutput(stderr)
		niche := fs.String("niche", "", "niche filter")
		limit := fs.Int("limit", 10, "max items")
		asJSON := fs.Bool("json", false, "JSON output")
		pipelineOn := fs.Bool("pipeline", false, "write picks under SSRAM_PIPELINE_DIR")
		if err := fs.Parse(rest); err != nil {
			return 2
		}
		items, source, err := eng.Today(*niche, *limit)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		fresh := trend.BoardFreshness(items, time.Now())
		payload := map[string]any{
			"ok": true, "status": "READY", "engine": "TrendRadar", "runtime": "go",
			"mode": "6A", "source": source, "niche": *niche, "items": items,
			"observed_on": fresh.ObservedOn, "age_days": fresh.AgeDays,
			"stale": fresh.Stale, "stale_after_days": fresh.StaleAfterDays,
		}
		if root := pipeline.Dir(*pipelineOn); root != "" {
			written, werr := pipeline.WriteTrendPicks(root, items, time.Now().UTC())
			if werr != nil {
				fmt.Fprintln(stderr, werr)
				return 1
			}
			payload["pipeline_dir"] = root
			payload["pipeline_picks"] = written
		}
		_ = store.RecordRun("trend", "6A", fmt.Sprintf("%v", payload["source"]))
		if *asJSON {
			return encodeJSON(stdout, payload)
		}
		fmt.Fprintf(stdout, "TrendRadar tren hari ini (%s) — %d item\n", source, len(items))
		if root, _ := payload["pipeline_dir"].(string); root != "" {
			fmt.Fprintf(stdout, "pipeline_dir %s\n", root)
		}
		printTrendFreshness(stdout, fresh)
		for i, it := range items {
			fmt.Fprintf(stdout, "%d. [%s/%s] %s\n", i+1, it.Platform, it.Niche, it.Title)
		}
		return 0
	case "bedah":
		fs := flag.NewFlagSet("trend bedah", flag.ContinueOnError)
		fs.SetOutput(stderr)
		deep := fs.Bool("deep-ml", false, "invoke workers/bedah-ml")
		asJSON := fs.Bool("json", false, "JSON output")
		flags, positional := splitFlags(rest)
		if err := fs.Parse(flags); err != nil {
			return 2
		}
		input := strings.TrimSpace(strings.Join(positional, " "))
		if input == "" {
			payload := map[string]any{
				"ok": true, "status": "READY", "engine": "TrendRadar", "mode": "6B",
				"formulas": formulaIDs(eng), "findings": findingIDs(eng),
				"usage": "ssram trend bedah <url|file|text> [--deep-ml] [--json]",
			}
			return encodeJSON(stdout, payload)
		}
		res, err := eng.Bedah(input, *deep)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		_ = store.RecordRun("trend", "6B", res.Formula.ID)
		if *asJSON || true {
			return encodeJSON(stdout, res)
		}
	case "ide":
		fs := flag.NewFlagSet("trend ide", flag.ContinueOnError)
		fs.SetOutput(stderr)
		niche := fs.String("niche", "", "niche")
		formula := fs.String("formula", "", "F01-F12 or K01-K05")
		makeMode := fs.String("mode", "", "1-5 or ugc|komik|kartun|remake|clip")
		handoff := fs.Bool("handoff", false, "save trend_handoffs row")
		asJSON := fs.Bool("json", false, "JSON output")
		if err := fs.Parse(rest); err != nil {
			return 2
		}
		ideas, hands, err := eng.Ide(*niche, *formula, *makeMode, *handoff)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		board, _, _ := eng.Today(*niche, 5)
		fresh := trend.BoardFreshness(board, time.Now())
		payload := map[string]any{
			"ok": true, "engine": "TrendRadar", "mode": "6C",
			"ideas": ideas, "handoffs": hands,
			"observed_on": fresh.ObservedOn, "age_days": fresh.AgeDays,
			"stale": fresh.Stale, "stale_after_days": fresh.StaleAfterDays,
		}
		_ = store.RecordRun("trend", "6C", *niche)
		if *asJSON {
			return encodeJSON(stdout, payload)
		}
		printTrendFreshness(stdout, fresh)
		for i, idea := range ideas {
			fmt.Fprintf(stdout, "%d. %s [%s %s] %s\n", i+1, idea.FormulaID, idea.Mode, idea.MenuCode, idea.Title)
			if *handoff && i < len(hands) {
				fmt.Fprintf(stdout, "   handoff %s -> ssram make %s --from-trend %s\n", hands[i].ID, idea.Mode, hands[i].ID)
			}
		}
		return 0
	case "serve":
		fs := flag.NewFlagSet("trend serve", flag.ContinueOnError)
		fs.SetOutput(stderr)
		addr := fs.String("addr", ":8787", "listen address")
		if err := fs.Parse(rest); err != nil {
			return 2
		}
		fmt.Fprintf(stdout, "ssram trend serve %s\n", *addr)
		if err := eng.Serve(*addr); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		return 0
	default:
		fmt.Fprintf(stderr, "unknown trend mode %q\n", mode)
		return 2
	}
	return 0
}

func printTrendFreshness(w io.Writer, fresh trend.Freshness) {
	date := fresh.ObservedOn
	if date == "" {
		date = "unknown"
	}
	if fresh.Stale {
		fmt.Fprintf(w, "observed_on %s · stale (older than %d day)\n", date, fresh.StaleAfterDays)
		return
	}
	fmt.Fprintf(w, "observed_on %s\n", date)
}

func encodeJSON(w io.Writer, v any) int {
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	_ = enc.Encode(v)
	return 0
}

func formulaIDs(eng *trend.Engine) []string {
	var ids []string
	for _, f := range eng.Library.Formulas {
		ids = append(ids, f.ID)
	}
	return ids
}

func findingIDs(eng *trend.Engine) []string {
	var ids []string
	for _, f := range eng.Library.Findings {
		ids = append(ids, f.ID)
	}
	return ids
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

	srcBudget := harness.SourceBudget(root)
	report["agents_bytes"] = srcBudget.AgentsBytes
	report["frontmatter_bytes"] = srcBudget.FrontmatterBytes
	report["agents_headroom"] = 1600 - srcBudget.AgentsBytes
	if srcBudget.AgentsBytes > 1550 {
		fail("agents_bytes", fmt.Errorf("AGENTS.md is %d B (need <= 1550)", srcBudget.AgentsBytes))
	}
	if 1600-srcBudget.AgentsBytes < 50 {
		fail("agents_headroom", fmt.Errorf("AGENTS.md headroom %d B < 50", 1600-srcBudget.AgentsBytes))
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
	formRep := guard.CheckFormulas(root)
	report["formulas"] = formRep
	if !formRep.OK {
		report["ok"] = false
	}
	motionRep := motion.CheckHealth(root)
	report["motion_2d"] = motionRep
	if !motionRep.OK {
		report["ok"] = false
	}
	htmlRep := htmlmotion.CheckHealth(root)
	report["html_motion"] = htmlRep
	if ok, _ := htmlRep["ok"].(bool); !ok {
		report["ok"] = false
	}
	gvRep := aivideo.CheckHealth(root)
	report["google_video"] = gvRep
	if ok, _ := gvRep["ok"].(bool); !ok {
		report["ok"] = false
	}
	mdRep := microdrama.SelfCheck()
	report["microdrama"] = mdRep
	if ok, _ := mdRep["ok"].(bool); !ok {
		report["ok"] = false
	}

	roles := pstack.MultiModelRoles("cursor")
	report["pstack_roles"] = roles
	report["pstack_muse_phases"] = pstack.Phases
	report["python_bin"] = paths.PythonBin()
	report["python_studio_deps"] = probePythonStudioDeps()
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
	fs := flag.NewFlagSet("ship", flag.ContinueOnError)
	fs.SetOutput(stderr)
	output := fs.String("output", "", "rendered mp4 that must match a render_receipt")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if strings.TrimSpace(*output) != "" {
		store, err := openLedger()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		defer store.Close()
		if err := render.VerifyReceipt(store, *output, ""); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
	}
	out, code, err := studio.Ship()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprint(stdout, out)
	return code
}

func cmdRender(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("render", flag.ContinueOnError)
	fs.SetOutput(stderr)
	mode := fs.String("mode", "", "komik|ugc|remake|clip|kartun")
	project := fs.String("project", "", "project directory")
	runID := fs.String("run", "", "run id")
	output := fs.String("output", "", "output mp4")
	audio := fs.String("audio", "", "master audio wav/mp3/m4a/ogg/flac")
	ambience := fs.String("ambience", "", "ambience bed audio")
	bgm := fs.String("bgm", "", "background music audio")
	subtitles := fs.String("subtitles", "", "burn-in subtitles srt|ass")
	allowPlaceholder := fs.Bool("allow-placeholder-audio", false, "visual-only tests: emit lavfi placeholder tone")
	wordTimings := fs.String("word-timings", "", "word-level timings json|vtt|srt")
	tightenVoice := fs.Bool("tighten-voice", false, "silenceremove dialogue before mix")
	proceduralBGM := fs.String("procedural-bgm", "", "lofi|tech|cinematic|upbeat")
	bgmBPM := fs.Int("bgm-bpm", 0, "procedural BGM tempo")
	referenceAudio := fs.String("reference-audio", "", "viral reference wav from ssram fetch-ref")
	audioMode := fs.String("audio-mode", "", "reference_audio|sync_for_platform|original_3layer")
	sourceURL := fs.String("source-url", "", "original viral source URL for sound_link.txt")
	audioTitle := fs.String("audio-title", "", "viral audio title for sound_link.txt")
	audioRights := fs.String("audio-rights", "", "own|licensed|reuse_accept_risk")
	engine := fs.String("engine", "", "ai-video|html-motion|motion-2d|photo-motion")
	provider := fs.String("provider", "", "elevenlabs|google-omni|google-veo|google-flow-free|google-browser")
	browserApp := fs.String("browser-app", "", "google-flow|google-vids")
	browserTarget := fs.String("browser-target", "", "extension|vm")
	browserFinish := fs.String("browser-finish", "", "hybrid|full-vids")
	style := fs.String("style", "", "html-motion style vox|kurzgesagt|fern|3b1b|launch")
	combo := fs.String("combo", "", "preset combo id; applies the combo look ffmpeg_vf")
	look := fs.String("look", "", "look preset id; overrides --combo default look")
	upscale := fs.String("upscale", "", "optional local upscale target (2k)")
	loudnorm := fs.Bool("loudnorm", false, "apply two-pass -16 LUFS loudnorm finishing before QA/receipt")
	asJSON := fs.Bool("json", false, "JSON output")
	pipelineOn := fs.Bool("pipeline", false, "write persona/ and queue/ under SSRAM_PIPELINE_DIR")
	pickID := fs.String("pick", "", "pipeline pick id")
	character := fs.String("character", "", "pipeline character id")
	caption := fs.String("caption", "", "pipeline package caption")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if *mode == "" || *project == "" {
		fmt.Fprintln(stderr, "usage: ssram render --mode <komik|ugc|remake|clip|kartun> --project <dir> [--engine <ai-video|html-motion|motion-2d|photo-motion>] [--provider <elevenlabs|google-omni|google-veo|google-flow-free|google-browser>] [--browser-app <google-flow|google-vids>] [--browser-target <extension|vm>] [--browser-finish <hybrid|full-vids>] [--style <vox|kurzgesagt|fern|3b1b|launch>] [--combo <id>] [--look <id>] [--run <run_id>] [--output <mp4>] [--audio <path>] [--ambience <path>] [--bgm <path>] [--subtitles <srt|ass>] [--word-timings <json|vtt|srt>] [--tighten-voice] [--procedural-bgm <style>] [--bgm-bpm <int>] [--reference-audio <wav>] [--audio-mode <reference_audio|sync_for_platform|original_3layer>] [--source-url <url>] [--audio-title <title>] [--allow-placeholder-audio] [--pipeline] [--pick <id>] [--json]")
		return 2
	}
	pipeRoot := pipeline.Dir(*pipelineOn)
	if pipeRoot != "" {
		if pipeline.SanitizeID(*pickID) == "" {
			fmt.Fprintln(stderr, "pipeline render requires --pick <pick_id>")
			return 2
		}
		if err := pipeline.EnsureLayout(pipeRoot); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if strings.TrimSpace(*output) == "" {
			*output = filepath.Join(pipeRoot, "persona", pipeline.SanitizeID(*pickID), "render.mp4")
		}
	}
	resolvedProvider := ""
	var browserOpt aivideo.BrowserOptions
	if strings.TrimSpace(*provider) != "" {
		p, perr := aivideo.ParseProvider(*provider)
		if perr != nil {
			fmt.Fprintln(stderr, perr)
			return 2
		}
		resolvedProvider = p.ID
		if strings.TrimSpace(*engine) == "" {
			*engine = "ai-video"
		}
	}
	if resolvedProvider == "google-browser" {
		opt, berr := aivideo.ResolveBrowserOptions(*browserApp, *browserTarget, *browserFinish)
		if berr != nil {
			fmt.Fprintln(stderr, berr)
			return 2
		}
		browserOpt = opt
	} else if strings.TrimSpace(*browserApp) != "" || strings.TrimSpace(*browserTarget) != "" || strings.TrimSpace(*browserFinish) != "" {
		fmt.Fprintln(stderr, "--browser-app/--browser-target/--browser-finish require --provider google-browser")
		return 2
	}
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	payload, err := render.Run(store, render.Options{
		Mode: *mode, Project: *project, RunID: *runID, Output: *output,
		Audio: *audio, Ambience: *ambience, BGM: *bgm, Subtitles: *subtitles,
		AllowPlaceholderAudio: *allowPlaceholder,
		WordTimings:           *wordTimings, TightenVoice: *tightenVoice,
		ProceduralBGM: *proceduralBGM, BGMBPM: *bgmBPM,
		ReferenceAudio: *referenceAudio, AudioMode: *audioMode,
		SourceURL: *sourceURL, AudioTitle: *audioTitle, AudioRights: *audioRights,
		Engine: *engine, Style: *style, Provider: resolvedProvider,
		BrowserApp: browserOpt.App, BrowserTarget: browserOpt.Target, BrowserFinish: browserOpt.Finish,
		Combo: *combo, Look: *look, Upscale: *upscale, Loudnorm: *loudnorm,
	})
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if pipeRoot != "" {
		pipeRes, perr := pipeline.WriteRender(pipeRoot, pipeline.RenderWork{
			PickID:    *pickID,
			Character: *character,
			Mode:      *mode,
			Project:   *project,
			OutputMP4: *output,
			Caption:   *caption,
			Payload:   payload,
		})
		if perr != nil {
			fmt.Fprintln(stderr, perr)
			return 1
		}
		payload["pipeline"] = pipeRes
		payload["pipeline_dir"] = pipeRoot
		fmt.Fprintf(stderr, "pipeline_dir %s\n", pipeRoot)
	}
	if *asJSON {
		_ = encodeJSON(stdout, payload)
	} else {
		_ = encodeJSON(stdout, payload)
	}
	if ok, _ := payload["ok"].(bool); !ok {
		return 1
	}
	return 0
}

func cmdDecompile(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("decompile", flag.ContinueOnError)
	fs.SetOutput(stderr)
	outDir := fs.String("out", "", "output directory")
	mode := fs.String("mode", "", "remake")
	asJSON := fs.Bool("json", false, "JSON output")
	flags, rest := splitFlags(args)
	if err := fs.Parse(flags); err != nil {
		return 2
	}
	if len(rest) == 0 {
		fmt.Fprintln(stderr, "usage: ssram decompile <video> [--out <dir>] [--mode remake]")
		return 2
	}
	video := rest[0]
	data, err := paths.EnsureData()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	dest := *outDir
	if dest == "" {
		dest = filepath.Join(data, "tmp", "decompile")
	}
	if err := os.MkdirAll(dest, 0o755); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	avoided, angle, seed := brain.PreRenderLines(store, filepath.Base(video), "decompile-"+*mode)
	brainPayload := map[string]any{
		"default_avoided": avoided,
		"fresh_angle":     angle,
		"seed":            seed,
	}
	brainPath := filepath.Join(dest, "brain.json")
	rawBrain, _ := json.Marshal(brainPayload)
	if err := os.WriteFile(brainPath, rawBrain, 0o644); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	script := filepath.Join(paths.StudioHome(), "studio", "decompile.py")
	pyArgs := []string{script, video, "--out", dest, "--json", "--brain-json", brainPath}
	if *mode != "" {
		pyArgs = append(pyArgs, "--mode", *mode)
	}
	cmd := exec.Command(paths.PythonBin(), pyArgs...)
	cmd.Dir = paths.StudioHome()
	tmp := filepath.Join(data, "tmp")
	_ = os.MkdirAll(tmp, 0o755)
	cmd.Env = append(os.Environ(),
		"PYTHONPATH="+paths.StudioHome(),
		"SSRAM_DATA_DIR="+data,
		"TMPDIR="+tmp,
		"TMP="+tmp,
		"TEMP="+tmp,
	)
	var stdoutBuf, stderrBuf strings.Builder
	cmd.Stdout = &stdoutBuf
	cmd.Stderr = &stderrBuf
	if err := cmd.Run(); err != nil {
		fmt.Fprintln(stderr, strings.TrimSpace(stderrBuf.String()+" "+stdoutBuf.String()))
		return 1
	}
	payload := map[string]any{}
	if jerr := json.Unmarshal(bytesTrim([]byte(stdoutBuf.String())), &payload); jerr != nil {
		fmt.Fprintln(stderr, stdoutBuf.String())
		return 1
	}
	payload["default_avoided"] = avoided
	payload["fresh_angle"] = angle
	payload["brain_seed"] = seed
	_ = store.RecordRun("decompile", *mode, video)
	if *asJSON {
		return encodeJSON(stdout, payload)
	}
	fmt.Fprintf(stdout, "decompiled %s\nVIDEO.md: %s\nstoryboard.json: %s\nDefault avoided: %s\nFresh angle/seed: %s\n",
		video, filepath.Join(dest, "VIDEO.md"), filepath.Join(dest, "storyboard.json"), avoided, angle)
	if tc, ok := payload["recommended_test_clip"].(map[string]any); ok && tc != nil {
		fmt.Fprintf(stdout, "Recommended test clip: shot #%v (%vs–%vs, reason: %v)\n",
			tc["shot_index"], tc["start"], tc["end"], tc["reason"])
	}
	if wav := filepath.Join(dest, "reference_audio.wav"); fileExists(wav) {
		fmt.Fprintf(stdout, "reference_audio.wav: %s\n", wav)
	}
	return 0
}

func probePythonStudioDeps() map[string]bool {
	deps := map[string]bool{"numpy": false, "PIL": false, "opentimelineio": false}
	cmd := exec.Command(paths.PythonBin(), "-c", `import importlib.util, json; print(json.dumps({m: importlib.util.find_spec(m) is not None for m in ("numpy","PIL","opentimelineio")}))`)
	out, err := cmd.Output()
	if err != nil {
		return deps
	}
	_ = json.Unmarshal(bytesTrim(out), &deps)
	return deps
}

func fileExists(path string) bool {
	_, err := os.Stat(path)
	return err == nil
}

func cmdFetchRef(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("fetch-ref", flag.ContinueOnError)
	fs.SetOutput(stderr)
	outDir := fs.String("out", "", "output directory")
	silentMotionRef := fs.Bool("silent-motion-ref", false, "also emit audio-stripped motion_ref_silent.mp4")
	fs.Bool("json", true, "JSON output")
	flags, rest := splitFlags(args)
	if err := fs.Parse(flags); err != nil {
		return 2
	}
	if len(rest) == 0 {
		fmt.Fprintln(stderr, "usage: ssram fetch-ref <url|local_video> [--out <dir>] [--silent-motion-ref]")
		return 2
	}
	source := rest[0]
	data, err := paths.EnsureData()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	dest := *outDir
	script := filepath.Join(paths.StudioHome(), "studio", "fetch_ref.py")
	pyArgs := []string{script, source, "--json"}
	if dest != "" {
		if err := os.MkdirAll(dest, 0o755); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		pyArgs = append(pyArgs, "--out", dest)
	}
	if *silentMotionRef {
		pyArgs = append(pyArgs, "--silent-motion-ref")
	}
	cmd := exec.Command(paths.PythonBin(), pyArgs...)
	cmd.Dir = paths.StudioHome()
	tmp := filepath.Join(data, "tmp")
	_ = os.MkdirAll(tmp, 0o755)
	cmd.Env = append(os.Environ(),
		"PYTHONPATH="+paths.StudioHome(),
		"SSRAM_DATA_DIR="+data,
		"TMPDIR="+tmp,
		"TMP="+tmp,
		"TEMP="+tmp,
	)
	var stdoutBuf, stderrBuf strings.Builder
	cmd.Stdout = &stdoutBuf
	cmd.Stderr = &stderrBuf
	runErr := cmd.Run()
	payload := map[string]any{}
	if jerr := json.Unmarshal(bytesTrim([]byte(stdoutBuf.String())), &payload); jerr != nil {
		fmt.Fprintln(stderr, strings.TrimSpace(stderrBuf.String()+" "+stdoutBuf.String()))
		return 1
	}
	store, err := openLedger()
	if err == nil {
		_ = store.RecordRun("fetch-ref", "", source)
		_ = store.Close()
	}
	_ = encodeJSON(stdout, payload)
	if runErr != nil {
		return 1
	}
	if ok, _ := payload["ok"].(bool); !ok {
		return 1
	}
	return 0
}

func cmdStoryPlan(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("story-plan", flag.ContinueOnError)
	fs.SetOutput(stderr)
	wordTimings := fs.String("word-timings", "", "path to JSON, SRT, VTT, or ASS timings")
	outDir := fs.String("out", "", "output project directory")
	product := fs.String("product", "", "single hero SKU name")
	subtheme := fs.String("subtheme", "general-story", "story sub-theme label")
	aspect := fs.String("aspect", "9:16", "aspect ratio")
	asJSON := fs.Bool("json", false, "JSON output")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if strings.TrimSpace(*wordTimings) == "" {
		fmt.Fprintln(stderr, "usage: ssram story-plan --word-timings <json|srt|vtt|ass> [--out <dir>] [--product <sku>] [--subtheme <name>] [--aspect 9:16] [--json]")
		return 2
	}
	data, err := paths.EnsureData()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	dest := strings.TrimSpace(*outDir)
	if dest == "" {
		dest = filepath.Join(data, "tmp", "story-plan")
	}
	if err := os.MkdirAll(dest, 0o755); err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	script := filepath.Join(paths.StudioHome(), "studio", "story_commerce.py")
	pyArgs := []string{
		script,
		"--word-timings", *wordTimings,
		"--out", dest,
		"--subtheme", *subtheme,
		"--aspect", *aspect,
		"--json",
	}
	if strings.TrimSpace(*product) != "" {
		pyArgs = append(pyArgs, "--product", *product)
	}
	cmd := exec.Command(paths.PythonBin(), pyArgs...)
	cmd.Dir = paths.StudioHome()
	tmp := filepath.Join(data, "tmp")
	_ = os.MkdirAll(tmp, 0o755)
	cmd.Env = append(os.Environ(),
		"PYTHONPATH="+paths.StudioHome(),
		"SSRAM_DATA_DIR="+data,
		"TMPDIR="+tmp,
		"TMP="+tmp,
		"TEMP="+tmp,
	)
	var stdoutBuf, stderrBuf strings.Builder
	cmd.Stdout = &stdoutBuf
	cmd.Stderr = &stderrBuf
	runErr := cmd.Run()
	payload := map[string]any{}
	if jerr := json.Unmarshal(bytesTrim([]byte(stdoutBuf.String())), &payload); jerr != nil {
		fmt.Fprintln(stderr, strings.TrimSpace(stderrBuf.String()+" "+stdoutBuf.String()))
		return 1
	}
	if *asJSON {
		_ = encodeJSON(stdout, payload)
	} else {
		fmt.Fprintf(stdout, "story-plan %s\nstoryboard.json: %v\nSTORY_PLAN.md: %v\nshots: %v (%.2fs) | single_product_ok=%v | hook_0_3s_ok=%v\n",
			*subtheme, payload["storyboard"], payload["story_plan_md"], payload["shot_count"],
			payload["duration_s"], payload["single_product_ok"], payload["hook_0_3s_ok"])
	}
	if runErr != nil {
		return 1
	}
	if ok, _ := payload["ok"].(bool); !ok {
		return 1
	}
	return 0
}

func bytesTrim(b []byte) []byte {
	s := strings.TrimSpace(string(b))
	if i := strings.Index(s, "{"); i >= 0 {
		return []byte(s[i:])
	}
	return []byte(s)
}

func copyFile(src, dst string) error {
	in, err := os.ReadFile(src)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	return os.WriteFile(dst, in, 0o755)
}

func cmdUpdate(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("update", flag.ContinueOnError)
	fs.SetOutput(stderr)
	resyncOnly := fs.Bool("resync-only", false, "internal: re-sync installed harnesses with rebuilt binary")
	_ = fs.Parse(args)

	root := paths.Root()
	if *resyncOnly {
		_ = paths.SaveRoot(root)
		synced, err := harness.ResyncInstalled(root, stdout)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if len(synced) == 0 {
			fmt.Fprintln(stdout, "no installed harnesses to re-sync")
		} else {
			for _, rec := range synced {
				fmt.Fprintf(stdout, "re-synced %s pack=%s dir=%s\n", rec.Target, rec.Pack, rec.Dir)
			}
		}
		return 0
	}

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
	if local := harness.LocalBin(); local != "" {
		if _, err := os.Stat(local); err == nil {
			if err := copyFile(bin, local); err != nil {
				fmt.Fprintln(stderr, err)
				return 1
			}
			fmt.Fprintf(stdout, "updated %s\n", local)
		}
	}
	_ = paths.SaveRoot(root)
	if os.Getenv("SSRAM_UPDATE_RESYNC") == "" {
		resync := exec.Command(bin, "update", "--resync-only")
		resync.Dir = root
		resync.Env = append(os.Environ(), "SSRAM_UPDATE_RESYNC=1", "SSRAM_ROOT="+root)
		resync.Stdout = stdout
		resync.Stderr = stderr
		if err := resync.Run(); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
	} else {
		synced, err := harness.ResyncInstalled(root, stdout)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if len(synced) == 0 {
			fmt.Fprintln(stdout, "no installed harnesses to re-sync")
		} else {
			for _, rec := range synced {
				fmt.Fprintf(stdout, "re-synced %s pack=%s dir=%s\n", rec.Target, rec.Pack, rec.Dir)
			}
		}
	}
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	eng, err := trend.Open(root, store)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	rep, err := eng.RefreshBrain()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	fmt.Fprintf(stdout, "brain refresh live_atoms=%v pruned=%v\n", rep["live_atoms"], rep["pruned"])
	return 0
}

func cmdInstall(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("install", flag.ContinueOnError)
	fs.SetOutput(stderr)
	target := fs.String("target", "", "harness target, or install dir when --harness is set")
	harnessName := fs.String("harness", "", "harness target (alias of --target)")
	pack := fs.String("pack", "creator", "pack")
	dir := fs.String("dir", "", "install dir")
	profiles := fs.String("profiles-dir", "", "antigravity profiles dir")
	dry := fs.Bool("dry-run", false, "dry run")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	resolvedTarget, resolvedDir := resolveInstallTarget(*harnessName, *target, *dir)
	if resolvedTarget == "" {
		fmt.Fprintln(stderr, "install requires --target or --harness")
		return 2
	}
	root := paths.Root()
	err := harness.Install(harness.Options{
		Root:        root,
		Target:      resolvedTarget,
		Pack:        *pack,
		Dir:         resolvedDir,
		ProfilesDir: *profiles,
		DryRun:      *dry,
		Stdout:      stdout,
	})
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if !*dry {
		_ = paths.SaveRoot(root)
	}
	return 0
}

func startEngine(raw string) string {
	if strings.TrimSpace(raw) == "" {
		return ""
	}
	return menu.NormalizeImprove("engine", raw)
}

func resolveInstallTarget(harnessName, target, dir string) (string, string) {
	h := strings.ToLower(strings.TrimSpace(harnessName))
	t := strings.TrimSpace(target)
	d := strings.TrimSpace(dir)
	if h != "" {
		if d == "" && t != "" && !harness.ValidTarget(strings.ToLower(t)) {
			d = t
		}
		return h, d
	}
	if t == "" {
		return "", d
	}
	if harness.ValidTarget(strings.ToLower(t)) {
		return strings.ToLower(t), d
	}
	return "", d
}

func splitFlags(args []string) (flags []string, rest []string) {
	for i := 0; i < len(args); i++ {
		a := args[i]
		if strings.HasPrefix(a, "-") {
			flags = append(flags, a)
			if !strings.Contains(a, "=") && i+1 < len(args) && !strings.HasPrefix(args[i+1], "-") {
				// boolean flags have no value
				switch strings.TrimLeft(a, "-") {
				case "json", "dry-run", "gas", "deep-ml", "handoff", "preview-only", "render", "tighten-voice":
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
		manLoaded, merr := mcp.LoadManifest(man)
		if merr != nil {
			fmt.Fprintln(stderr, merr)
			return 1
		}
		_ = enc.Encode(map[string]any{"binaries": list, "optional": manLoaded.Optional})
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

func cmdComic(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram comic <validate|prompts|placeholders|build|convert|check> --project <dir> [--style color|bw_line|manga_tone] [--json]")
		return 2
	}
	pyArgs := append([]string{}, args...)
	hasJSON := false
	for _, a := range args {
		if a == "--json" {
			hasJSON = true
			break
		}
	}
	if !hasJSON {
		pyArgs = append(pyArgs, "--json")
	}
	payload, errOut, err := comic.Run(3*time.Minute, pyArgs...)
	if err != nil {
		fmt.Fprintln(stderr, err)
		if errOut != "" {
			fmt.Fprintln(stderr, errOut)
		}
		return 1
	}
	code := encodeJSON(stdout, payload)
	if ok, _ := payload["ok"].(bool); !ok {
		return 1
	}
	return code
}

func cmdMotion(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram motion <lint|render|props>")
		return 2
	}
	switch args[0] {
	case "props":
		payload, err := motion.Props()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		return encodeJSON(stdout, payload)
	case "lint":
		if len(args) < 2 {
			fmt.Fprintln(stderr, "usage: ssram motion lint <timeline.json>")
			return 2
		}
		payload, err := motion.Lint(args[1])
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		code := encodeJSON(stdout, payload)
		if ok, _ := payload["ok"].(bool); !ok {
			return 1
		}
		return code
	case "render":
		fs := flag.NewFlagSet("motion render", flag.ContinueOnError)
		fs.SetOutput(stderr)
		mode := fs.String("submode", "3A", "3A|3B|3C|3D")
		prompt := fs.String("prompt", "", "prompt")
		outDir := fs.String("out", "", "output dir")
		improve := fs.String("improve", "Auto", "improve")
		intensity := fs.String("intensity", "Brutal", "intensity")
		transition := fs.String("transition", "Panel Halus", "transition")
		pacing := fs.String("pacing", "Adem & Kebaca (2.0-3.5s)", "pacing")
		audio := fs.String("audio", "3-Layer Lengkap", "audio")
		if err := fs.Parse(args[1:]); err != nil {
			return 2
		}
		payload, err := motion.Render(motion.Options{
			Submode: *mode, Prompt: *prompt, OutDir: *outDir, Render: true,
			Improve: *improve, Intensity: *intensity, Transition: *transition, Pacing: *pacing, Audio: *audio,
		})
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		code := encodeJSON(stdout, payload)
		if ok, _ := payload["ok"].(bool); !ok {
			return 1
		}
		return code
	default:
		fmt.Fprintf(stderr, "unknown motion action %q\n", args[0])
		return 2
	}
}

func cmdDrama(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram drama <lint|init>")
		return 2
	}
	switch args[0] {
	case "lint":
		fs := flag.NewFlagSet("drama lint", flag.ContinueOnError)
		fs.SetOutput(stderr)
		asJSON := fs.Bool("json", false, "JSON output")
		flags, rest := splitFlags(args[1:])
		if err := fs.Parse(flags); err != nil {
			return 2
		}
		if len(rest) < 1 {
			fmt.Fprintln(stderr, "usage: ssram drama lint <episode.json> [--json]")
			return 2
		}
		rep, err := microdrama.LintFile(rest[0])
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if *asJSON {
			_ = encodeJSON(stdout, rep)
		} else {
			printDramaReport(stdout, rep)
		}
		if !rep.OK {
			return 1
		}
		return 0
	case "init":
		fs := flag.NewFlagSet("drama init", flag.ContinueOnError)
		fs.SetOutput(stderr)
		brand := fs.String("brand", "studiozxz", "brand lock")
		flags, rest := splitFlags(args[1:])
		if err := fs.Parse(flags); err != nil {
			return 2
		}
		if len(rest) < 1 {
			fmt.Fprintln(stderr, "usage: ssram drama init <dir> [--brand studiozxz]")
			return 2
		}
		path, err := microdrama.WriteStarter(rest[0], *brand)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		fmt.Fprintf(stdout, "wrote %s\n", path)
		return 0
	default:
		fmt.Fprintf(stderr, "unknown drama action %q\n", args[0])
		return 2
	}
}

func printDramaReport(w io.Writer, rep microdrama.Report) {
	if rep.OK {
		fmt.Fprintf(w, "PASS drama lint series=%q episode=%d brand=%s\n", rep.Series, rep.Episode, rep.Brand)
	} else {
		fmt.Fprintf(w, "FAIL drama lint series=%q episode=%d brand=%s\n", rep.Series, rep.Episode, rep.Brand)
	}
	for _, f := range rep.Findings {
		shot := f.ShotID
		if shot == "" {
			shot = "-"
		}
		fmt.Fprintf(w, "  %s shot=%s %s\n    fix: %s\n", f.Code, shot, f.Message, f.Fix)
	}
	for _, f := range rep.Warnings {
		shot := f.ShotID
		if shot == "" {
			shot = "-"
		}
		fmt.Fprintf(w, "  WARN %s shot=%s %s\n    fix: %s\n", f.Code, shot, f.Message, f.Fix)
	}
	if rep.Reminder != "" {
		fmt.Fprintf(w, "  reminder: %s\n", rep.Reminder)
	}
}

func cmdBrain(args []string, stdout, stderr io.Writer) int {
	store, err := openLedger()
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	defer store.Close()
	if len(args) > 0 && strings.EqualFold(args[0], "refresh") {
		eng, err := trend.Open(paths.Root(), store)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		rep, err := eng.RefreshBrain()
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		return encodeJSON(stdout, rep)
	}
	return brain.CLI(store, args, stdout, stderr)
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
	output := fs.String("output", "", "rendered mp4 requiring a matching render_receipt")
	requireReceipt := fs.Bool("require-receipt", false, "fail closed unless a valid render_receipt exists")
	avoided := fs.String("default-avoided", "", "BRAIN-01 default pick that was avoided")
	move := fs.String("move", "", "BRAIN-01 creative move summary")
	opening := fs.String("opening", "", "opening hook")
	reason := fs.String("reason", "", "why this move fits")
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
		cp, err = eng.AdvanceWithMove(*runID, *evidence, pstack.CreativeMoveInput{
			DefaultAvoided: *avoided, MoveSummary: *move, OpeningHook: *opening, Reason: *reason,
		})
	case "verify":
		if render.RequiresReceipt(store, *runID, *output, *requireReceipt) {
			if err := render.VerifyReceipt(store, *output, *runID); err != nil {
				fmt.Fprintln(stderr, err)
				return 1
			}
		}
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

func cmdSetup(args []string, stdout, stderr io.Writer) int {
	fs := flag.NewFlagSet("setup", flag.ContinueOnError)
	fs.SetOutput(stderr)
	name := fs.String("name", "", "project name")
	archetype := fs.String("archetype", "microdrama", "studio archetype: microdrama|virtual-ip|story-commerce")
	targetsRaw := fs.String("targets", "", "target sosmed: 1=Semua (8 platform), 2-9, atau nama, mis. instagram,tiktok,seleverse")
	asJSON := fs.Bool("json", false, "JSON output")
	flags, rest := splitFlags(args)
	if err := fs.Parse(flags); err != nil {
		return 2
	}
	if len(rest) < 1 {
		fmt.Fprintln(stderr, "usage: ssram setup <project_dir> [--name <project_name>] [--archetype <microdrama|virtual-ip|story-commerce>] [--targets <1|2-9|nama,...>] [--json]")
		return 2
	}
	if _, err := setup.ParseArchetype(*archetype); err != nil {
		fmt.Fprintln(stderr, err)
		return 2
	}
	// Validate --targets before setup.Run writes any files.
	var targets []string
	targetsSet := false
	fs.Visit(func(f *flag.Flag) {
		if f.Name == "targets" {
			targetsSet = true
		}
	})
	if targetsSet {
		parsed, err := setup.ParseTargets(*targetsRaw)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 2
		}
		targets = parsed
	}
	res, err := setup.Run(setup.Options{ProjectDir: rest[0], ProjectName: *name, Archetype: *archetype, Targets: targets})
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if *asJSON {
		raw, err := json.Marshal(res)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		var payload map[string]any
		if err := json.Unmarshal(raw, &payload); err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		payload["menu"] = menu.SetupTree
		payload["menu_text"] = menu.RenderSetupTree()
		return encodeJSON(stdout, payload)
	}
	fmt.Fprint(stdout, setup.FormatHuman(res))
	return 0
}

func cmdPreset(args []string, stdout, stderr io.Writer) int {
	if len(args) == 0 {
		fmt.Fprintln(stderr, "usage: ssram preset <list|show|suggest>")
		return 2
	}
	switch args[0] {
	case "list":
		fs := flag.NewFlagSet("preset list", flag.ContinueOnError)
		fs.SetOutput(stderr)
		layer := fs.String("layer", "", "looks|cameras|lighting|transitions|combos")
		genre := fs.String("genre", "", "combo genre filter")
		asJSON := fs.Bool("json", false, "JSON output")
		if err := fs.Parse(args[1:]); err != nil {
			return 2
		}
		rows, err := presets.List(*layer, *genre)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if *asJSON {
			_ = encodeJSON(stdout, map[string]any{"ok": true, "count": len(rows), "presets": rows})
			return 0
		}
		for _, row := range rows {
			extra := row.Genre
			if extra == "" {
				extra = row.PaletteFamily
			}
			if extra != "" {
				fmt.Fprintf(stdout, "%s\t%s\t%s\t%s\n", row.Layer, row.ID, row.Name, extra)
			} else {
				fmt.Fprintf(stdout, "%s\t%s\t%s\n", row.Layer, row.ID, row.Name)
			}
		}
		return 0
	case "show":
		fs := flag.NewFlagSet("preset show", flag.ContinueOnError)
		fs.SetOutput(stderr)
		asJSON := fs.Bool("json", false, "JSON output")
		flags, rest := splitFlags(args[1:])
		if err := fs.Parse(flags); err != nil {
			return 2
		}
		if len(rest) < 1 {
			fmt.Fprintln(stderr, "usage: ssram preset show <id> [--json]")
			return 2
		}
		hit, err := presets.Get(rest[0])
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if hit.Layer == presets.LayerCombos {
			resolved, rerr := presets.ResolveCombo(hit.ID)
			if rerr != nil {
				fmt.Fprintln(stderr, rerr)
				return 1
			}
			if *asJSON {
				_ = encodeJSON(stdout, resolved)
				return 0
			}
			printResolvedCombo(stdout, resolved)
			return 0
		}
		if *asJSON {
			_ = encodeJSON(stdout, hit)
			return 0
		}
		printPresetHit(stdout, hit)
		return 0
	case "suggest":
		fs := flag.NewFlagSet("preset suggest", flag.ContinueOnError)
		fs.SetOutput(stderr)
		genre := fs.String("genre", "", "microdrama|ugc|drama-ad|luxury-ad|anime|manhwa|explainer")
		avoid := fs.String("avoid", "", "comma-separated combo ids to exclude")
		asJSON := fs.Bool("json", false, "JSON output")
		if err := fs.Parse(args[1:]); err != nil {
			return 2
		}
		if strings.TrimSpace(*genre) == "" {
			fmt.Fprintln(stderr, "usage: ssram preset suggest --genre <g> [--avoid <id1,id2>] [--json]")
			return 2
		}
		var avoidIDs []string
		for _, part := range strings.Split(*avoid, ",") {
			part = strings.TrimSpace(part)
			if part != "" {
				avoidIDs = append(avoidIDs, part)
			}
		}
		combo, err := presets.Suggest(*genre, avoidIDs)
		if err != nil {
			fmt.Fprintln(stderr, err)
			return 1
		}
		if *asJSON {
			_ = encodeJSON(stdout, combo)
			return 0
		}
		fmt.Fprintf(stdout, "%s\t%s\t%s\t%s\t%s\n", combo.ID, combo.Name, combo.Genre, combo.PaletteFamily, combo.EnergyTag)
		fmt.Fprintf(stdout, "why_not_generic: %s\n", combo.WhyNotGeneric)
		return 0
	default:
		fmt.Fprintf(stderr, "unknown preset action %q\n", args[0])
		return 2
	}
}

func printResolvedCombo(w io.Writer, resolved *presets.ResolvedCombo) {
	c := resolved.Combo
	fmt.Fprintf(w, "combo %s - %s\n", c.ID, c.Name)
	fmt.Fprintf(w, "genre=%s palette=%s energy=%s aspect=%s\n", c.Genre, c.PaletteFamily, c.EnergyTag, c.AspectRatio)
	fmt.Fprintf(w, "look %s - %s\n  vf: %s\n  cue: %s\n", resolved.Look.ID, resolved.Look.Name, resolved.Look.FFmpegVF, resolved.Look.PromptGradeCue)
	fmt.Fprintf(w, "lighting %s - %s\n  %s\n", resolved.Lighting.ID, resolved.Lighting.Name, resolved.Lighting.PromptLightingCue)
	fmt.Fprintln(w, "beat cameras:")
	beats := make([]string, 0, len(resolved.BeatCameras))
	for beat := range resolved.BeatCameras {
		beats = append(beats, beat)
	}
	sortStrings(beats)
	for _, beat := range beats {
		cam := resolved.BeatCameras[beat]
		fmt.Fprintf(w, "  %s: %s (%s)\n", beat, cam.ID, cam.PromptLine1Template)
	}
	fmt.Fprintln(w, "transitions:")
	for _, tr := range resolved.Transitions {
		fmt.Fprintf(w, "  %s - %s [%s]\n", tr.ID, tr.Name, tr.Category)
	}
	fmt.Fprintf(w, "audio: %.0f LUFS, BGM duck %.0f dB - %s\n", c.AudioProfile.TargetLUFS, c.AudioProfile.BGMDuckDB, c.AudioProfile.Notes)
	fmt.Fprintf(w, "why_not_generic: %s\n", c.WhyNotGeneric)
}

func printPresetHit(w io.Writer, hit *presets.Hit) {
	switch hit.Layer {
	case presets.LayerLooks:
		look := hit.Look
		fmt.Fprintf(w, "look %s - %s\npalette=%s energy=%s mood=%s\nvf: %s\ncue: %s\n", look.ID, look.Name, look.PaletteFamily, look.EnergyTag, look.Mood, look.FFmpegVF, look.PromptGradeCue)
	case presets.LayerCameras:
		cam := hit.Camera
		fmt.Fprintf(w, "camera %s - %s\n%s\naxis: %s\n%s\n", cam.ID, cam.Name, cam.PromptLine1Template, cam.MovementAxis, cam.BlockingNote)
	case presets.LayerLighting:
		lit := hit.Lighting
		fmt.Fprintf(w, "lighting %s - %s\n%dK %s\n%s\n", lit.ID, lit.Name, lit.ColorTempK, lit.KeyMotivation, lit.PromptLightingCue)
	case presets.LayerTransitions:
		tr := hit.Transition
		fmt.Fprintf(w, "transition %s - %s [%s]\n%s\n%s\n%s\n", tr.ID, tr.Name, tr.Category, tr.TimingSpec, tr.AudioRule, tr.WhenToUse)
	default:
		fmt.Fprintf(w, "%s %s\n", hit.Layer, hit.ID)
	}
}

func sortStrings(in []string) {
	for i := 0; i < len(in); i++ {
		for j := i + 1; j < len(in); j++ {
			if in[j] < in[i] {
				in[i], in[j] = in[j], in[i]
			}
		}
	}
}
