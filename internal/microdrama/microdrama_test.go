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
	if !strings.Contains(rep.Reminder, "AI Info") {
		t.Fatalf("missing Instagram AI Info reminder: %q", rep.Reminder)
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

func TestSlopEpisodeFailsClosed(t *testing.T) {
	rep := Lint(SlopEpisode())
	if rep.OK {
		t.Fatal("slop fixture must fail")
	}
	for _, code := range []string{"OPTICS-01", "OPTICS-02", "OPTICS-03", "OPTICS-04", "MICRODRAMA-01", "MICRODRAMA-02", "MICRODRAMA-03"} {
		if !hasCode(rep, code) {
			t.Fatalf("slop fixture missing %s; got %v\n%s", code, codes(rep), findingText(rep))
		}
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
