package presets

import (
	"os"
	"os/exec"
	"strings"
	"testing"

	"github.com/fahmi0812/SSRAM7A/registry"
)

func TestLibraryCountsUniqueIDsAndAvoidTells(t *testing.T) {
	lib, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	if len(lib.Looks) != 14 || len(lib.Cameras) != 12 || len(lib.Lighting) != 7 || len(lib.Transitions) != 8 || len(lib.Combos) != 14 {
		t.Fatalf("want 14/12/7/8/14, got %d/%d/%d/%d/%d",
			len(lib.Looks), len(lib.Cameras), len(lib.Lighting), len(lib.Transitions), len(lib.Combos))
	}
	total := len(lib.Looks) + len(lib.Cameras) + len(lib.Lighting) + len(lib.Transitions) + len(lib.Combos)
	if total != 55 {
		t.Fatalf("want 55 entries, got %d", total)
	}

	seen := map[string]string{}
	check := func(layer, id string, tells []string) {
		t.Helper()
		if id == "" {
			t.Fatalf("%s empty id", layer)
		}
		if prev, ok := seen[id]; ok {
			t.Fatalf("duplicate id %s in %s and %s", id, prev, layer)
		}
		seen[id] = layer
		if len(tells) == 0 {
			t.Fatalf("%s %s missing avoid_tells", layer, id)
		}
		for _, tell := range tells {
			if strings.TrimSpace(tell) == "" {
				t.Fatalf("%s %s has empty avoid_tell", layer, id)
			}
		}
	}
	for _, look := range lib.Looks {
		check(LayerLooks, look.ID, look.AvoidTells)
		if strings.TrimSpace(look.FFmpegVF) == "" {
			t.Fatalf("look %s missing ffmpeg_vf", look.ID)
		}
	}
	for _, cam := range lib.Cameras {
		check(LayerCameras, cam.ID, cam.AvoidTells)
		if !strings.Contains(cam.PromptLine1Template, "mm") {
			t.Fatalf("camera %s prompt_line1_template must include lens mm: %q", cam.ID, cam.PromptLine1Template)
		}
	}
	for _, lit := range lib.Lighting {
		check(LayerLighting, lit.ID, lit.AvoidTells)
	}
	for _, tr := range lib.Transitions {
		check(LayerTransitions, tr.ID, tr.AvoidTells)
	}
	for _, combo := range lib.Combos {
		if combo.ID == "" {
			t.Fatal("combo empty id")
		}
		if prev, ok := seen[combo.ID]; ok {
			t.Fatalf("duplicate id %s in %s and combos", combo.ID, prev)
		}
		seen[combo.ID] = LayerCombos
		if strings.TrimSpace(combo.WhyNotGeneric) == "" {
			t.Fatalf("combo %s missing why_not_generic", combo.ID)
		}
	}

	wantLooks := []string{
		"a24-warm-cafe", "dreamy-candy-pop", "2000s-romcom-kodak", "korean-morning-linen",
		"wong-kar-wai-rain", "neon-night-seoul", "nordic-overcast-slate", "late-night-sodium",
		"clean-ugc-daylight", "luxury-editorial-mono-gold", "anime-cel-vivid", "vox-editorial-crisp",
		"y2k-ccd-direct-flash", "dv-camcorder-candid",
	}
	for _, id := range wantLooks {
		if seen[id] != LayerLooks {
			t.Fatalf("missing look %s", id)
		}
	}
}

func TestComboReferencesExist(t *testing.T) {
	lib, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	looks := map[string]bool{}
	for _, look := range lib.Looks {
		looks[look.ID] = true
	}
	cams := map[string]bool{}
	for _, cam := range lib.Cameras {
		cams[cam.ID] = true
	}
	lights := map[string]bool{}
	for _, lit := range lib.Lighting {
		lights[lit.ID] = true
	}
	trans := map[string]bool{}
	for _, tr := range lib.Transitions {
		trans[tr.ID] = true
	}
	for _, combo := range lib.Combos {
		if !looks[combo.LookID] {
			t.Fatalf("combo %s unknown look_id %s", combo.ID, combo.LookID)
		}
		if !lights[combo.LightingID] {
			t.Fatalf("combo %s unknown lighting_id %s", combo.ID, combo.LightingID)
		}
		if len(combo.BeatCameras) == 0 {
			t.Fatalf("combo %s missing beat_cameras", combo.ID)
		}
		for beat, camID := range combo.BeatCameras {
			if !cams[camID] {
				t.Fatalf("combo %s beat %s unknown camera %s", combo.ID, beat, camID)
			}
		}
		if len(combo.TransitionIDs) == 0 {
			t.Fatalf("combo %s missing transition_ids", combo.ID)
		}
		for _, tid := range combo.TransitionIDs {
			if !trans[tid] {
				t.Fatalf("combo %s unknown transition %s", combo.ID, tid)
			}
		}
		resolved, err := ResolveCombo(combo.ID)
		if err != nil {
			t.Fatal(err)
		}
		if resolved.Look.ID != combo.LookID || resolved.Lighting.ID != combo.LightingID {
			t.Fatalf("resolve mismatch for %s", combo.ID)
		}
		if len(resolved.BeatCameras) != len(combo.BeatCameras) || len(resolved.Transitions) != len(combo.TransitionIDs) {
			t.Fatalf("resolve expansion incomplete for %s", combo.ID)
		}
	}
}

func TestSuggestRotatesAwayFromAvoidedCombos(t *testing.T) {
	avoided, err := ResolveCombo("romcom-2000s-warm")
	if err != nil {
		t.Fatal(err)
	}
	got, err := Suggest("microdrama", []string{"romcom-2000s-warm"})
	if err != nil {
		t.Fatal(err)
	}
	if got.ID == "romcom-2000s-warm" {
		t.Fatal("Suggest must not return an avoided combo")
	}
	if got.Genre != "microdrama" {
		t.Fatalf("want microdrama, got %s", got.Genre)
	}
	if got.PaletteFamily == avoided.Combo.PaletteFamily {
		t.Fatalf("Suggest should prefer contrasting palette_family, got %s", got.PaletteFamily)
	}
	if got.EnergyTag == avoided.Combo.EnergyTag {
		t.Fatalf("Suggest should prefer contrasting energy_tag, got %s", got.EnergyTag)
	}

	second, err := Suggest("microdrama", []string{"romcom-2000s-warm", got.ID})
	if err != nil {
		t.Fatal(err)
	}
	if second.ID == "romcom-2000s-warm" || second.ID == got.ID {
		t.Fatalf("second suggest reused avoided ids: %s", second.ID)
	}

	ugc, err := Suggest("ugc", nil)
	if err != nil {
		t.Fatal(err)
	}
	if ugc.Genre != "ugc" {
		t.Fatalf("ugc suggest genre %s", ugc.Genre)
	}
}

func TestListAndGet(t *testing.T) {
	all, err := List("", "")
	if err != nil {
		t.Fatal(err)
	}
	if len(all) != 55 {
		t.Fatalf("list all want 55, got %d", len(all))
	}
	looks, err := List("looks", "")
	if err != nil {
		t.Fatal(err)
	}
	if len(looks) != 14 {
		t.Fatalf("list looks want 14, got %d", len(looks))
	}
	combos, err := List("combos", "explainer")
	if err != nil {
		t.Fatal(err)
	}
	if len(combos) != 2 {
		t.Fatalf("explainer combos want 2, got %d", len(combos))
	}
	hit, err := Get("romcom-2000s-warm")
	if err != nil {
		t.Fatal(err)
	}
	if hit.Layer != LayerCombos || hit.Combo == nil {
		t.Fatalf("get combo: %+v", hit)
	}
	if _, err := Get("no-such-preset"); err == nil {
		t.Fatal("unknown id must fail")
	}
}

func TestResolveRenderLookOverride(t *testing.T) {
	id, vf, err := ResolveRenderLook("romcom-2000s-warm", "")
	if err != nil {
		t.Fatal(err)
	}
	if id != "2000s-romcom-kodak" || vf == "" {
		t.Fatalf("combo default look: %s %s", id, vf)
	}
	id, vf, err = ResolveRenderLook("romcom-2000s-warm", "clean-ugc-daylight")
	if err != nil {
		t.Fatal(err)
	}
	if id != "clean-ugc-daylight" || vf == "" {
		t.Fatalf("--look must override combo look, got %s", id)
	}
	if _, _, err := ResolveRenderLook("no-such-combo", ""); err == nil {
		t.Fatal("unknown combo must fail")
	}
}

func TestLooksFFmpegSmoke(t *testing.T) {
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Fatal("ffmpeg must be on PATH for look smoke tests")
	}
	lib, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	if len(lib.Looks) != 14 {
		t.Fatalf("want 14 looks, got %d", len(lib.Looks))
	}
	for _, look := range lib.Looks {
		look := look
		t.Run(look.ID, func(t *testing.T) {
			cmd := exec.Command("ffmpeg",
				"-v", "error",
				"-f", "lavfi",
				"-i", "testsrc2=duration=0.2:size=320x180:rate=10",
				"-vf", look.FFmpegVF,
				"-f", "null",
				"-",
			)
			out, err := cmd.CombinedOutput()
			if err != nil {
				t.Fatalf("ffmpeg_vf failed for %s: %v\n%s\nvf=%s", look.ID, err, out, look.FFmpegVF)
			}
		})
	}
}

func TestLoadFallsBackToEmbeddedCopy(t *testing.T) {
	if len(registryfs.PresetsJSON) == 0 {
		t.Fatal("embedded presets.json is empty")
	}
	lib, err := Parse(registryfs.PresetsJSON)
	if err != nil {
		t.Fatal(err)
	}
	if len(lib.Combos) != 14 {
		t.Fatalf("embedded parse combos %d", len(lib.Combos))
	}
}

func TestNoBrandLeak(t *testing.T) {
	raw, err := os.ReadFile("../../registry/presets.json")
	if err != nil {
		t.Fatal(err)
	}
	text := strings.ToLower(string(raw))
	for _, leak := range []string{"@studiozxz", "studiozxz", "fahmi", "elara", "vivienne", "julian"} {
		if strings.Contains(text, leak) {
			t.Fatalf("preset registry leaked %q", leak)
		}
	}
}

func TestNoLiteralFilmPrintBorderCues(t *testing.T) {
	lib, err := Load()
	if err != nil {
		t.Fatal(err)
	}
	if len(lib.Looks) != 14 {
		t.Fatalf("want 14 looks, got %d", len(lib.Looks))
	}
	triggers := []string{
		"kodak gold 200 print",
		"film print",
		"film border",
		"sprocket",
		"polaroid frame",
	}
	stripGuardrail := func(s string) string {
		return strings.ReplaceAll(strings.ToLower(s), strings.ToLower(OmniBorderlessGuardrail), " ")
	}
	for _, look := range lib.Looks {
		cue := stripGuardrail(look.PromptGradeCue)
		if !strings.Contains(look.PromptGradeCue, OmniBorderlessGuardrail) {
			t.Fatalf("look %s prompt_grade_cue missing Omni borderless guardrail", look.ID)
		}
		for _, trigger := range triggers {
			if strings.Contains(cue, trigger) {
				t.Fatalf("look %s prompt_grade_cue contains literal print-border trigger %q: %s", look.ID, trigger, look.PromptGradeCue)
			}
		}
	}
	for _, combo := range lib.Combos {
		why := strings.ToLower(combo.WhyNotGeneric)
		for _, trigger := range append(triggers, "kodak print") {
			if strings.Contains(why, trigger) {
				t.Fatalf("combo %s why_not_generic contains literal print-border trigger %q: %s", combo.ID, trigger, combo.WhyNotGeneric)
			}
		}
	}
	if OmniBorderlessGuardrail != "full-bleed borderless frame, no film borders or sprocket holes" {
		t.Fatalf("unexpected OmniBorderlessGuardrail: %q", OmniBorderlessGuardrail)
	}
	got := WithOmniBorderlessGuardrail("warm gold-amber grade")
	if !strings.Contains(got, OmniBorderlessGuardrail) {
		t.Fatalf("helper must append guardrail, got %q", got)
	}
	if WithOmniBorderlessGuardrail(got) != got {
		t.Fatal("helper must be idempotent")
	}
}
