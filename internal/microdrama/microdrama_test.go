package microdrama

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func codes(rep Report) []string {
	var out []string
	for _, f := range rep.Findings {
		out = append(out, f.Code)
	}
	return out
}

func hasCode(rep Report, code string) bool {
	for _, f := range rep.Findings {
		if f.Code == code {
			return true
		}
	}
	return false
}

func findingText(rep Report) string {
	var b strings.Builder
	for _, f := range rep.Findings {
		b.WriteString(f.Code)
		b.WriteString(" ")
		b.WriteString(f.ShotID)
		b.WriteString(" ")
		b.WriteString(f.Message)
		b.WriteString("\n")
	}
	return b.String()
}

func TestValidEpisode1Passes(t *testing.T) {
	rep := Lint(ValidEpisode1())
	if !rep.OK {
		t.Fatalf("Episode 1 fixture must pass:\n%s", findingText(rep))
	}
	if len(rep.Warnings) != 0 {
		t.Fatalf("v2 Episode 1 must pass 11/11 with 0 warnings: %+v", rep.Warnings)
	}
	if len(rep.Gates) != 11 {
		t.Fatalf("want 11 gates, got %d: %v", len(rep.Gates), rep.Gates)
	}
	if !strings.Contains(rep.Reminder, "AI Info") {
		t.Fatalf("missing Instagram AI Info reminder: %q", rep.Reminder)
	}
}

func TestLegacyValidEpisode1PassesWithWarnings(t *testing.T) {
	rep := Lint(LegacyValidEpisode1())
	if !rep.OK {
		t.Fatalf("legacy Episode 1 must stay backward-compatible:\n%s", findingText(rep))
	}
	if len(rep.Warnings) == 0 {
		t.Fatal("legacy manifest should emit non-breaking v2 warnings")
	}
	want := map[string]bool{"LOC-01": false, "DRAMA-04": false, "PROMPT-01": false}
	for _, w := range rep.Warnings {
		if _, ok := want[w.Code]; ok {
			want[w.Code] = true
		}
	}
	for code, seen := range want {
		if !seen {
			t.Fatalf("legacy warnings missing %s: %+v", code, rep.Warnings)
		}
	}
}

func TestBalconyRailingSplitFailsOptics01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Prompt += " Elara stands centered against a balcony iron railing that cuts across her waist."
		sh.ShallowDOFOverride = false
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-01") {
		t.Fatalf("balcony railing split must fail OPTICS-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestStaircaseVanishingPointFailsOptics01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 2, func(sh *Shot) {
		sh.Prompt += " Vivienne is bisected by a stone staircase; left banister and right treads do not share a horizon."
		sh.ShallowDOFOverride = false
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-01") {
		t.Fatalf("staircase VP error must fail OPTICS-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestHorizonSplitFailsOptics01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 3, func(sh *Shot) {
		sh.Horizon = "horizon split"
		sh.Prompt = strings.ReplaceAll(sh.Prompt, "level horizon", "horizon split")
		sh.Prompt += " ocean horizon sits at the chin while the cafe table is seen from a steeper downward angle."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-01") {
		t.Fatalf("horizon split must fail OPTICS-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestThreeCharacterOmniFaceMergeFails(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 6, func(sh *Shot) {
		sh.Characters = []string{"elara", "vivienne", "julian"}
		sh.Framing = FramingTwoShot
		sh.Prompt += " three faces share the Omni frame."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-02") {
		t.Fatalf("3-char Omni shot must fail MICRODRAMA-02: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestOrbit360FailsOptics04(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.CameraAxis = "360 orbit"
		sh.Easing = "constant speed"
		sh.Prompt += " dynamic 360 orbit around the subject at constant speed."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-04") {
		t.Fatalf("360 orbit must fail OPTICS-04: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestMissingKeyLightFailsOptics03(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 4, func(sh *Shot) {
		sh.KeyLight = "dramatic lighting from all sides"
		sh.Prompt = "shot on 35mm film, 50mm prime lens, f/1.8 shallow depth of field, eye-level camera, single-point perspective, level horizon, golden ratio off-center. dramatic cinematic lighting from all sides."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-03") {
		t.Fatalf("missing key-light must fail OPTICS-03: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestDuration180HardFails(t *testing.T) {
	spec := ValidEpisode1()
	spec.TargetDurationSec = 180
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-01") {
		t.Fatalf(">=180s must fail MICRODRAMA-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestTooManyOmniRefsFail(t *testing.T) {
	spec := ValidEpisode1()
	spec.OmniRefImages = []string{"1", "2", "3", "4", "5", "6", "7"}
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-02") {
		t.Fatalf(">6 Omni refs must fail MICRODRAMA-02: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestMissingAIDisclosureFails(t *testing.T) {
	spec := ValidEpisode1()
	spec.AIDisclosureRequired = false
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-03") {
		t.Fatalf("missing AI Info disclosure must fail MICRODRAMA-03: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestStudiozxzLanguageAndSubtitleLock(t *testing.T) {
	spec := ValidEpisode1()
	spec.Language = "id"
	spec.SubtitleMode = "dual_indo_en"
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-01") {
		t.Fatalf("studiozxz must lock en + clean_en_only: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestSoloRatioBelow70Fails(t *testing.T) {
	spec := ValidEpisode1()
	for i := range spec.Shots {
		spec.Shots[i].Framing = FramingTwoShot
		spec.Shots[i].Characters = []string{"elara", "julian"}
	}
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-02") {
		t.Fatalf("solo ratio <70%% must fail: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestUnknownCastIDFails(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 0, func(sh *Shot) {
		sh.Characters = []string{"ghost"}
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-02") {
		t.Fatalf("unknown cast id must fail: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestShallowDOFOverrideAllowsSplitTrap(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.ShallowDOFOverride = true
		sh.Lens = "50mm f/1.8"
		sh.Prompt += " distant balcony iron railing melted into f/1.8 bokeh, shallow depth of field."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("override + f/1.8 bokeh should pass split-trap: %s", findingText(rep))
	}
}

func TestDurationWarnOutsideTargetWindow(t *testing.T) {
	spec := ValidEpisode1()
	spec.TargetDurationSec = 50
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("50s should warn, not fail: %s", findingText(rep))
	}
	if len(rep.Warnings) == 0 {
		t.Fatal("expected MICRODRAMA-01 duration warning")
	}
}

func hasWarning(rep Report, code string) bool {
	for _, w := range rep.Warnings {
		if w.Code == code {
			return true
		}
	}
	return false
}

func TestStandaloneFormatMode38sPassesClean(t *testing.T) {
	spec := ValidEpisode1()
	spec.FormatMode = FormatModeStandalone
	spec.TargetDurationSec = 38
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("standalone 38s must pass MICRODRAMA-01:\n%s", findingText(rep))
	}
	if hasCode(rep, "MICRODRAMA-01") {
		t.Fatalf("standalone 38s must emit 0 MICRODRAMA-01 findings:\n%s", findingText(rep))
	}
	if len(rep.Findings) != 0 {
		t.Fatalf("standalone 38s must emit 0 findings: %+v", rep.Findings)
	}
	if len(rep.Warnings) != 0 {
		t.Fatalf("standalone 38s must emit 0 warnings: %+v", rep.Warnings)
	}
}

func TestStandaloneFormatMode65sWarns(t *testing.T) {
	spec := ValidEpisode1()
	spec.FormatMode = FormatModeStandalone
	spec.TargetDurationSec = 65
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("standalone 65s should warn, not fail: %s", findingText(rep))
	}
	if !hasWarning(rep, "MICRODRAMA-01") {
		t.Fatalf("standalone 65s must emit a MICRODRAMA-01 warning: %+v", rep.Warnings)
	}
}

func TestOmittedFormatMode45sKeepsSerializedWarning(t *testing.T) {
	spec := ValidEpisode1()
	spec.FormatMode = ""
	spec.TargetDurationSec = 45
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("legacy 45s should warn, not fail: %s", findingText(rep))
	}
	if !hasWarning(rep, "MICRODRAMA-01") {
		t.Fatalf("omitted format_mode at 45s must keep the serialized MICRODRAMA-01 warning: %+v", rep.Warnings)
	}
}

func TestInvalidFormatModeFailsMICRODRAMA01(t *testing.T) {
	spec := ValidEpisode1()
	spec.FormatMode = "anthology"
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-01") {
		t.Fatalf("invalid format_mode must fail MICRODRAMA-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
	found := false
	for _, f := range rep.Findings {
		if f.Code == "MICRODRAMA-01" && strings.Contains(f.Message, "format_mode") && strings.Contains(f.Fix, "standalone") && strings.Contains(f.Fix, "serialized") {
			found = true
			break
		}
	}
	if !found {
		t.Fatalf("invalid format_mode error must name standalone and serialized: %s", findingText(rep))
	}
}

func TestStandaloneDuration180HardFails(t *testing.T) {
	spec := ValidEpisode1()
	spec.FormatMode = FormatModeStandalone
	spec.TargetDurationSec = 180
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "MICRODRAMA-01") {
		t.Fatalf("standalone >=180s must fail MICRODRAMA-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestSlopEpisodeFailsClosed(t *testing.T) {
	rep := Lint(SlopEpisode())
	if rep.OK {
		t.Fatal("slop fixture must fail")
	}
	for _, code := range []string{"OPTICS-01", "OPTICS-02", "OPTICS-03", "OPTICS-04", "MICRODRAMA-01", "MICRODRAMA-02", "MICRODRAMA-03", "LOC-01", "ASSET-01", "PROMPT-01", "DRAMA-04"} {
		if !hasCode(rep, code) {
			t.Fatalf("slop fixture missing %s; got %v\n%s", code, codes(rep), findingText(rep))
		}
	}
}

func TestMissingLocationLockFailsLOC01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Locations[0].MotivatedLight = ""
	spec.Locations[0].Reverse180Ref = ""
	spec.Locations[0].ThreeQuarterAngle = false
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "LOC-01") {
		t.Fatalf("broken 4-check location must fail LOC-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestUnknownLocationIDFailsLOC01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 0, func(sh *Shot) {
		sh.LocationID = "ghost-hall"
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "LOC-01") {
		t.Fatalf("unknown location_id must fail LOC-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestStrictV2RequiresLocations(t *testing.T) {
	spec := ValidEpisode1()
	spec.Locations = nil
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "LOC-01") {
		t.Fatalf("strict_v2 without locations must fail LOC-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestRecurringPropWithoutLockFailsASSET01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Props[0].RefImage = ""
	spec.Props[0].Owner = ""
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "ASSET-01") {
		t.Fatalf("recurring prop without lock must fail ASSET-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestUnknownPropIDFailsASSET01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 2, func(sh *Shot) {
		sh.Props = []string{"ghost-prop"}
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "ASSET-01") {
		t.Fatalf("unknown prop id must fail ASSET-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestFacialMuscleMicromanagementFailsPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Prompt += " furrowed brow, left lip twitch."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "PROMPT-01") {
		t.Fatalf("facial-muscle cues must fail PROMPT-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestImageSlopTellFailsPROMPT01(t *testing.T) {
	spec := MutateShot(LegacyValidEpisode1(), 1, func(sh *Shot) {
		sh.Prompt += " waxy skin, deep focus, cyberpunk neon."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "PROMPT-01") {
		t.Fatalf("image slop tells must fail PROMPT-01 even on legacy: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestStrictV2MissingLine1FailsPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.ShotSize = ""
		sh.Angle = ""
		sh.Prompt = "Elara hears the clause and does not blink. shot on 35mm film, 50mm prime lens, f/1.8 shallow depth of field, eye-level camera, single-point perspective, level horizon, golden ratio off-center composition with foreground midground background, warm chandelier key light from upper-left casting soft shadows to lower-right, matching single specular catchlight in both eyes"
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "PROMPT-01") {
		t.Fatalf("strict_v2 missing Line-1 must fail PROMPT-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestIncompleteDramaArcFailsDRAMA04(t *testing.T) {
	spec := ValidEpisode1()
	spec.DramaArc.Cliffhanger = ""
	spec.DramaArc.MusicDeadStopShot = "missing"
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "DRAMA-04") {
		t.Fatalf("incomplete drama_arc must fail DRAMA-04: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestStrictV2RequiresDramaArc(t *testing.T) {
	spec := ValidEpisode1()
	spec.DramaArc = nil
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "DRAMA-04") {
		t.Fatalf("strict_v2 without drama_arc must fail DRAMA-04: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestLegacyJSONWithoutV2FieldsStillParses(t *testing.T) {
	raw := []byte(`{"series":"The Plus-One Clause","episode":1,"brand":"studiozxz","language":"en","aspect_ratio":"9:16","target_duration_sec":75,"hook_0_3s":"She arrived as the plus-one.","subtitle_mode":"clean_en_only","ai_disclosure_required":true,"omni_ref_images":["refs/elara-face.png"],"cast":[{"id":"elara","name":"Elara","role":"lead","ref_image":"refs/elara-face.png","wardrobe_anchor":"black silk column gown"}],"shots":[]}`)
	spec, err := Parse(raw)
	if err != nil {
		t.Fatal(err)
	}
	if spec.StrictV2 || spec.DramaArc != nil || len(spec.Locations) != 0 || spec.FormatMode != "" {
		t.Fatalf("pre-v2 json must unmarshal with zero v2 fields: %+v", spec)
	}
}

func TestMugshotFailsOptics02(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Composition = "centered mugshot"
		sh.Prompt = strings.ReplaceAll(sh.Prompt, "golden ratio off-center composition with foreground midground background", "centered mugshot dead center")
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-02") {
		t.Fatalf("mugshot must fail OPTICS-02: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestWideAnglePortraitFailsOptics01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Lens = "24mm wide-angle"
		sh.Prompt += " 24mm wide-angle fisheye interior ballroom portrait."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "OPTICS-01") {
		t.Fatalf("wide-angle portrait must fail OPTICS-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
}

func TestLoadAndStarterRoundTrip(t *testing.T) {
	dir := t.TempDir()
	path, err := WriteStarter(dir, "studiozxz")
	if err != nil {
		t.Fatal(err)
	}
	spec, err := Load(path)
	if err != nil {
		t.Fatal(err)
	}
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("starter must lint clean: %s", findingText(rep))
	}
	raw, _ := json.Marshal(spec)
	if _, err := Parse(raw); err != nil {
		t.Fatal(err)
	}
}

func TestSelfCheck(t *testing.T) {
	rep := SelfCheck()
	if ok, _ := rep["ok"].(bool); !ok {
		t.Fatalf("self-check failed: %+v", rep)
	}
}

func TestLintFileMissing(t *testing.T) {
	_, err := LintFile(filepath.Join(t.TempDir(), "missing.json"))
	if err == nil {
		t.Fatal("missing file must error")
	}
	if _, err := os.Stat("."); err != nil {
		t.Fatal(err)
	}
}

func TestOptionalPresetFieldsOmittedStayValid(t *testing.T) {
	rep := Lint(ValidEpisode1())
	if !rep.OK {
		t.Fatalf("fixture without preset fields must still pass:\n%s", findingText(rep))
	}
}

func TestKnownPresetFieldsPassLint(t *testing.T) {
	spec := ValidEpisode1()
	spec.PresetCombo = "romcom-2000s-warm"
	spec.LookPreset = "2000s-romcom-kodak"
	spec.LightingPreset = "cafe-backlight-rim"
	spec.Shots[0].CameraPreset = "35mm-foreground-bokeh"
	spec.Shots[0].TransitionPreset = "j-cut-dialogue-lead"
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("known preset ids must pass:\n%s", findingText(rep))
	}
}

func TestFilmPrintBorderCueFailsPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Prompt += " Kodak Gold 200 print with sprocket holes and a polaroid frame."
	})
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "PROMPT-01") {
		t.Fatalf("literal film-print border cues must fail PROMPT-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
	found := false
	for _, f := range rep.Findings {
		if f.Code == "PROMPT-01" && strings.Contains(f.Fix, "full-bleed borderless frame") && strings.Contains(f.Fix, "FFmpeg post") {
			found = true
			break
		}
	}
	if !found {
		t.Fatalf("PROMPT-01 film-border fail must carry the Omni/FFmpeg remediation: %s", findingText(rep))
	}
}

func TestFilmPrintBorderNegatedPassesPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Prompt += " full-bleed borderless frame, no film borders or sprocket holes."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("negated borderless guardrail must stay valid:\n%s", findingText(rep))
	}
	if len(rep.Warnings) != 0 {
		t.Fatalf("negated borderless guardrail must emit 0 warnings: %+v", rep.Warnings)
	}
}

func TestThreePersonWideRowWarnsMICRODRAMA02(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 6, func(sh *Shot) {
		sh.Prompt += " three-person wide row across the ballroom."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("3-person wide prompt on a 2-character shot should warn, not fail: %s", findingText(rep))
	}
	if !hasWarning(rep, "MICRODRAMA-02") {
		t.Fatalf("3-person wide row must emit a MICRODRAMA-02 warning: %+v", rep.Warnings)
	}
}

func TestSimultaneousSpeakersWarnMICRODRAMA02(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 6, func(sh *Shot) {
		sh.Prompt += " both characters speak overlapping dialogue."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("simultaneous speakers should warn, not fail: %s", findingText(rep))
	}
	if !hasWarning(rep, "MICRODRAMA-02") {
		t.Fatalf("multiple simultaneous speakers must emit a MICRODRAMA-02 warning: %+v", rep.Warnings)
	}
}

func TestAntiAnomalyPropWarnsASSET01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 2, func(sh *Shot) {
		sh.Prompt += " two-sided smartphone with the phone screen facing both, then sipping cup."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("anti-anomaly prop advisory must stay warning-level: %s", findingText(rep))
	}
	if !hasWarning(rep, "ASSET-01") {
		t.Fatalf("high-anomaly prop interaction must emit an ASSET-01 warning: %+v", rep.Warnings)
	}
}

func TestUnknownPresetFieldsFailLint(t *testing.T) {
	spec := ValidEpisode1()
	spec.PresetCombo = "not-a-real-combo"
	spec.LookPreset = "not-a-real-look"
	spec.LightingPreset = "not-a-real-light"
	spec.Shots[1].CameraPreset = "not-a-real-camera"
	spec.Shots[2].TransitionPreset = "not-a-real-transition"
	rep := Lint(spec)
	if rep.OK || !hasCode(rep, "PRESET-01") {
		t.Fatalf("unknown preset ids must fail PRESET-01: ok=%v\n%s", rep.OK, findingText(rep))
	}
	text := findingText(rep)
	for _, needle := range []string{"not-a-real-combo", "not-a-real-look", "not-a-real-light", "not-a-real-camera", "not-a-real-transition"} {
		if !strings.Contains(text, needle) {
			t.Fatalf("missing unknown id %s in findings:\n%s", needle, text)
		}
	}
}

func TestBareFilmGrainInOmniWarnsPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Kind = KindOmniVideo
		sh.Prompt += " Subtle 35mm film grain across the highlights."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("bare film grain in omni_video should warn, not fail: %s", findingText(rep))
	}
	if !hasWarning(rep, "PROMPT-01") {
		t.Fatalf("bare film grain in omni_video must emit a PROMPT-01 warning: %+v", rep.Warnings)
	}
	found := false
	for _, w := range rep.Warnings {
		if w.Code == "PROMPT-01" && strings.Contains(w.Fix, "full-bleed borderless frame, no film borders") && strings.Contains(w.Fix, "FFmpeg post") {
			found = true
			break
		}
	}
	if !found {
		t.Fatalf("PROMPT-01 bare film-grain warning must carry the borderless/FFmpeg remediation: %+v", rep.Warnings)
	}
}

func TestFilmGrainWithBorderlessGuardPassesPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Kind = KindOmniVideo
		sh.Prompt += " Subtle 35mm film grain, full-bleed borderless frame, no film borders."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("film grain with borderless guard must pass: %s", findingText(rep))
	}
	if hasWarning(rep, "PROMPT-01") {
		t.Fatalf("film grain with borderless guard must emit 0 PROMPT-01 warnings: %+v", rep.Warnings)
	}
}

func TestCastColorSwatchesValidPassesASSET01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Cast[0].ColorSwatches = []string{"#D9A78B", "#1C1816", "#111111", "#C9A227", "#3A2D28"}
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("valid 5-swatch palette must pass: %s", findingText(rep))
	}
	if hasWarning(rep, "ASSET-01") {
		t.Fatalf("valid 4-6 hex color_swatches must emit 0 ASSET-01 warnings: %+v", rep.Warnings)
	}
}

func TestCastColorSwatchesOutOfRangeOrMalformedWarnsASSET01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Cast[0].ColorSwatches = []string{"#D9A78B", "black", "#111"}
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("color_swatches check must stay warning-level: %s", findingText(rep))
	}
	if !hasWarning(rep, "ASSET-01") {
		t.Fatalf("malformed/out-of-range color_swatches must emit ASSET-01 warnings: %+v", rep.Warnings)
	}
	var sawMalformed, sawCount bool
	for _, w := range rep.Warnings {
		if w.Code == "ASSET-01" && strings.Contains(w.Message, "malformed hex") {
			sawMalformed = true
		}
		if w.Code == "ASSET-01" && strings.Contains(w.Message, "lock 4-6 #RRGGBB") {
			sawCount = true
		}
	}
	if !sawMalformed || !sawCount {
		t.Fatalf("expected both malformed and count ASSET-01 warnings, got: %+v", rep.Warnings)
	}
}

func TestCastIncidentalPropWithoutSelfieWarnsASSET01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Cast[0].SheetNotes = "3-panel neutral gray sheet holding a coffee cup and office lanyard"
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("incidental prop check must stay warning-level: %s", findingText(rep))
	}
	if !hasWarning(rep, "ASSET-01") {
		t.Fatalf("incidental handheld prop on base sheet must emit ASSET-01 warning: %+v", rep.Warnings)
	}
}

func TestCastIncidentalPropWithSelfieContextPassesASSET01(t *testing.T) {
	spec := ValidEpisode1()
	spec.Cast[0].SheetNotes = "mirror selfie pose holding smartphone"
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("selfie pose must pass: %s", findingText(rep))
	}
	if hasWarning(rep, "ASSET-01") {
		t.Fatalf("explicit selfie pose must not trigger incidental prop ASSET-01 warning: %+v", rep.Warnings)
	}
}

func TestSpinWithoutContinuousTurnGuardWarnsPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Kind = KindOmniVideo
		sh.Prompt += " She executes a fast 360° spin in the corridor."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("unguarded spin check must stay warning-level: %s", findingText(rep))
	}
	if !hasWarning(rep, "PROMPT-01") {
		t.Fatalf("unguarded 360 spin must emit PROMPT-01 warning: %+v", rep.Warnings)
	}
}

func TestSpinWithContinuousTurnGuardPassesPROMPT01(t *testing.T) {
	spec := MutateShot(ValidEpisode1(), 1, func(sh *Shot) {
		sh.Kind = KindOmniVideo
		sh.Prompt += " She executes a fast 360° spin with continuous rotation frame-by-frame, no jump cuts, skirt flaring outward and settling naturally."
	})
	rep := Lint(spec)
	if !rep.OK {
		t.Fatalf("guarded continuous spin must pass: %s", findingText(rep))
	}
	if hasWarning(rep, "PROMPT-01") {
		t.Fatalf("guarded continuous spin must emit 0 PROMPT-01 warnings: %+v", rep.Warnings)
	}
}
