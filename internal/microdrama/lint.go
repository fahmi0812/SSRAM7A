package microdrama

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

var (
	primeLensRe   = regexp.MustCompile(`\b(35|50|85)\s*mm\b`)
	focalMMRe     = regexp.MustCompile(`\b(\d{1,3})\s*mm\b`)
	apertureRe    = regexp.MustCompile(`\bf\s*/?\s*(\d+(?:\.\d+)?)\b`)
	bokehAperture = regexp.MustCompile(`\bf\s*/?\s*(1\.8|1\.9|2(?:\.0)?)\b`)
)

var splitTraps = []string{
	"balcony railing",
	"iron railing",
	"stone staircase",
	"staircase",
	"checkered tile",
	"tile grid",
	"large mirror",
}

var wideAngleTokens = []string{
	"wide-angle",
	"wide angle",
	"fisheye",
	"fish-eye",
	"fish eye",
}

var mugshotTokens = []string{
	"centered mugshot",
	"dead center",
	"dead-center",
	"symmetrical passport",
	"passport photo",
	"centered symmetrical",
}

var compositionTokens = []string{
	"golden ratio",
	"fibonacci",
	"rule of thirds",
	"rule-of-thirds",
	"off-center",
	"off center",
	"foreground/midground/background",
	"foreground, midground, background",
	"foreground midground background",
}

var keyLightDirections = []string{
	"upper-left",
	"upper left",
	"upper-right",
	"upper right",
	"side window",
	"from the left",
	"from the right",
	"from left",
	"from right",
	"key light from",
	"key-light from",
	"chandelier key",
	"window key",
}

var multiLightSlop = []string{
	"lighting from all sides",
	"omnidirectional lighting",
	"omnidirectional light",
	"flat even studio lighting everywhere",
	"flat even studio lighting",
	"dramatic lighting from all sides",
	"dramatic cinematic lighting from all sides",
	"lit from all sides",
}

var easingTokens = []string{
	"slow-in",
	"slow-out",
	"slow in",
	"slow out",
	"eases smoothly",
	"settles gently",
	"ease-in",
	"ease-out",
	"ease in",
	"ease out",
	"ease-in-out",
}

var orbitSlop = []string{
	"360 orbit",
	"360-orbit",
	"dynamic orbit",
	"swooping drone",
	"free 3d camera",
	"free 3-d camera",
	"constant speed",
	"linear pan",
	"orbit around",
	"camera orbit",
}

var dualSubtitleTokens = []string{
	"dual subtitle",
	"dual indo",
	"bilingual subtitle",
	"indo/en",
	"indonesian and english subtitle",
	"yellow clipper",
	"flashy yellow",
}

// Lint runs OPTICS-01..04 and MICRODRAMA-01..03 fail-closed.
func Lint(spec EpisodeSpec) Report {
	rep := Report{
		OK:      true,
		Series:  spec.Series,
		Episode: spec.Episode,
		Brand:   spec.Brand,
		Gates:   append([]string{}, Gates...),
	}
	lintFormat(&rep, spec)
	lintCastAndShots(&rep, spec)
	lintDisclosure(&rep, spec)
	if len(rep.Findings) > 0 {
		rep.OK = false
	}
	return rep
}

// LintFile loads path then lints it.
func LintFile(path string) (Report, error) {
	spec, err := Load(path)
	if err != nil {
		return Report{}, err
	}
	return Lint(spec), nil
}

func lintFormat(rep *Report, spec EpisodeSpec) {
	if strings.TrimSpace(spec.AspectRatio) != AspectVertical {
		fail(rep, "MICRODRAMA-01", "", "aspect_ratio must be 9:16", "Set aspect_ratio to \"9:16\" for vertical serialized microdrama.")
	}
	dur := spec.TargetDurationSec
	if dur >= HardFailDuration {
		fail(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f >= 180s hard-fails Instagram non-follower reach", dur), "Keep the episode under 180s; target 60-90s.")
	} else if dur < MinDurationSec || dur > MaxDurationSec {
		fail(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f is outside [45, 179]", dur), "Set target_duration_sec between 45 and 179; aim for 60-90s.")
	} else if dur < TargetDurationMin || dur > TargetDurationMax {
		warn(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f is outside the 60-90s target window", dur), "Aim for 60-90s serialized runtime.")
	}
	if strings.TrimSpace(spec.Hook03s) == "" {
		fail(rep, "MICRODRAMA-01", "", "hook_0_3s is empty", "Write a bold 0-3s hook card / opening line.")
	}
	if spec.brandKey() == BrandStudioZXZ {
		if strings.ToLower(strings.TrimSpace(spec.Language)) != LanguageEnglish {
			fail(rep, "MICRODRAMA-01", "", "studiozxz requires language == en (Global Full English)", "Set language to \"en\".")
		}
		if strings.ToLower(strings.TrimSpace(spec.SubtitleMode)) != SubtitleCleanEN {
			fail(rep, "MICRODRAMA-01", "", "studiozxz requires subtitle_mode == clean_en_only", "Set subtitle_mode to \"clean_en_only\". Dual Indo/EN or flashy yellow clipper captions are blocked.")
		}
	}
	blob := episodeBlob(spec)
	if hasAny(blob, dualSubtitleTokens...) {
		fail(rep, "MICRODRAMA-01", "", "dual Indo/EN subtitles or flashy yellow clipper captions detected", "Use clean English-only subtitles.")
	}
}

func lintCastAndShots(rep *Report, spec EpisodeSpec) {
	if len(spec.OmniRefImages) > MaxOmniRefImages {
		fail(rep, "MICRODRAMA-02", "", fmt.Sprintf("omni_ref_images has %d entries; Google Vids Bahan hard limit is 6", len(spec.OmniRefImages)), "Keep at most 6 Omni reference images.")
	}
	castIDs := map[string]struct{}{}
	for _, c := range spec.Cast {
		id := strings.TrimSpace(c.ID)
		if id == "" {
			fail(rep, "MICRODRAMA-02", "", "cast member missing id", "Give every cast member a stable id.")
			continue
		}
		castIDs[id] = struct{}{}
	}
	if len(spec.Shots) == 0 {
		fail(rep, "MICRODRAMA-02", "", "episode has no shots", "Add still and omni_video shots before burning quota.")
		return
	}

	characterShots := 0
	soloShots := 0
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		kind := strings.ToLower(strings.TrimSpace(sh.Kind))
		if kind != KindStill && kind != KindOmniVideo {
			fail(rep, "MICRODRAMA-02", id, fmt.Sprintf("unknown shot kind %q", sh.Kind), "Use kind still or omni_video.")
		}
		for _, cid := range sh.Characters {
			cid = strings.TrimSpace(cid)
			if cid == "" {
				continue
			}
			if _, ok := castIDs[cid]; !ok {
				fail(rep, "MICRODRAMA-02", id, fmt.Sprintf("unknown cast id %q", cid), "Reference only cast[].id values.")
			}
		}
		if kind == KindOmniVideo && len(sh.Characters) > MaxOmniCharacters {
			fail(rep, "MICRODRAMA-02", id, fmt.Sprintf("omni_video lists %d characters; max is 2 to prevent face-merge", len(sh.Characters)), "Split the beat into solo close-ups or a 2-character shot.")
		}
		if len(sh.Characters) > 0 {
			characterShots++
			fr := strings.ToLower(strings.TrimSpace(sh.Framing))
			if fr == FramingSoloCloseup || fr == FramingSoloMedium {
				soloShots++
			}
		}
		lintOptics(rep, sh, id, kind)
	}
	if characterShots == 0 {
		fail(rep, "MICRODRAMA-02", "", "no character shots found", "Add solo close-up / medium coverage for the cast.")
		return
	}
	ratio := float64(soloShots) / float64(characterShots)
	if ratio < MinSoloRatio {
		fail(rep, "MICRODRAMA-02", "", fmt.Sprintf("solo close-up/medium ratio %.0f%% is below 70%% (target 75-80%%)", ratio*100), "Raise solo_closeup + solo_medium coverage to at least 70% of character shots.")
	}
}

func lintDisclosure(rep *Report, spec EpisodeSpec) {
	rep.Reminder = "Ship check: toggle Instagram AI Info on the photorealistic AI upload (mandatory since Dec 2, 2026) or the episode loses Explore/Reels non-follower distribution."
	if !spec.AIDisclosureRequired {
		fail(rep, "MICRODRAMA-03", "", "photorealistic AI episode omitted ai_disclosure_required: true", "Set ai_disclosure_required to true and toggle Instagram AI Info on upload.")
	}
}

func lintOptics(rep *Report, sh Shot, id, kind string) {
	text := shotBlob(sh)
	if !primeLensRe.MatchString(text) {
		fail(rep, "OPTICS-01", id, "missing explicit prime lens (35mm/50mm/85mm)", "Lock shot on 35mm film with a 50mm or 85mm prime lens.")
	}
	if !hasShallowAperture(text) {
		fail(rep, "OPTICS-01", id, "missing shallow aperture f/1.8-f/2.8", "Add f/1.8 or f/2.0 shallow depth of field.")
	}
	if !hasCameraHeight(text) {
		fail(rep, "OPTICS-01", id, "missing eye-level or explicit camera height", "State eye-level camera or an explicit camera height.")
	}
	if !hasAny(text, "single-point perspective", "single point perspective", "1-point perspective", "one-point perspective") {
		fail(rep, "OPTICS-01", id, "missing single-point perspective lock", "Add single-point perspective so parallel lines share one vanishing point.")
	}
	if !hasAny(text, "level horizon", "horizon level", "leveled horizon", "levelled horizon") {
		fail(rep, "OPTICS-01", id, "missing level horizon / horizon split risk", "Lock a level horizon aligned to the subject eye-line.")
	}
	if hasAny(text, "horizon split", "split horizon", "mismatched horizon", "tilted horizon") {
		fail(rep, "OPTICS-01", id, "horizon split / vanishing-point inconsistency", "Regenerate with one level horizon and a single vanishing point.")
	}
	if isInteriorOrPortrait(sh, text) && isWideAngle(text) {
		fail(rep, "OPTICS-01", id, "wide-angle / fisheye / <28mm lens on interior or portrait shot", "Use a 35/50/85mm prime; do not use wide-angle distortion on interiors or portraits.")
	}
	if trap := firstMatch(text, splitTraps...); trap != "" {
		if !sh.ShallowDOFOverride || !hasBokehOverride(text) {
			fail(rep, "OPTICS-01", id, fmt.Sprintf("architectural split-trap %q without shallow_dof_override + f/1.8-f/2.0 bokeh", trap), "Move the subject off the railing/stair/tile/mirror, or set shallow_dof_override true and write f/1.8-f/2.0 bokeh.")
		}
	}

	if hasAny(text, mugshotTokens...) {
		fail(rep, "OPTICS-02", id, "dead-center symmetrical mugshot framing", "Reframe with golden ratio, Fibonacci, rule of thirds, or off-center composition.")
	}
	if !hasComposition(text) {
		fail(rep, "OPTICS-02", id, "missing explicit non-mugshot composition", "Add golden ratio, Fibonacci, rule of thirds, off-center, or foreground/midground/background.")
	}

	if hasAny(text, multiLightSlop...) {
		fail(rep, "OPTICS-03", id, "ambiguous multi-source lighting", "Lock one key-light direction plus a matching shadow vector and eye catchlight.")
	}
	if !hasAny(text, keyLightDirections...) {
		fail(rep, "OPTICS-03", id, "missing explicit single key-light direction", "Name one key light, e.g. warm chandelier key light from upper-left.")
	}
	if !hasAny(text, "shadow", "catchlight", "catch light", "catch-light") {
		fail(rep, "OPTICS-03", id, "missing shadow vector / eye catchlight consistency cue", "Add matching shadows and a single specular catchlight in both eyes.")
	}

	if kind != KindOmniVideo {
		return
	}
	if hasAny(text, orbitSlop...) {
		fail(rep, "OPTICS-04", id, "multi-axis / orbit / linear camera melt", "Use one axis only: locked tripod, straight dolly-in, gentle pan, or subtle handheld micro-breathe.")
	}
	if !hasAny(text, easingTokens...) {
		fail(rep, "OPTICS-04", id, "missing slow-in/slow-out easing", "Write camera begins still, eases smoothly into the move, and settles gently to a stop.")
	}
	axes := cameraAxes(text)
	if len(axes) == 0 {
		fail(rep, "OPTICS-04", id, "missing single camera axis", "Pick exactly one axis: locked tripod, static, straight dolly-in, gentle pan, or subtle handheld micro-breathe.")
	} else if len(axes) > 1 {
		fail(rep, "OPTICS-04", id, fmt.Sprintf("more than one camera axis (%s)", strings.Join(axes, ", ")), "Keep max 1 camera axis per Omni clip.")
	}
}

func hasShallowAperture(text string) bool {
	matches := apertureRe.FindAllStringSubmatch(text, -1)
	for _, m := range matches {
		v, err := strconv.ParseFloat(m[1], 64)
		if err != nil {
			continue
		}
		if v >= 1.8 && v <= 2.8 {
			return true
		}
	}
	return false
}

func hasBokehOverride(text string) bool {
	if !bokehAperture.MatchString(text) {
		return false
	}
	return hasAny(text, "bokeh", "shallow depth of field", "shallow dof", "shallow depth-of-field")
}

func hasCameraHeight(text string) bool {
	return hasAny(text,
		"eye-level", "eye level", "camera height",
		"chest-level", "chest level", "waist-level", "waist level",
		"hip-level", "hip level", "low-angle", "low angle",
		"high-angle", "high angle", "shoulder-level", "shoulder level",
	)
}

func isWideAngle(text string) bool {
	if hasAny(text, wideAngleTokens...) {
		return true
	}
	for _, m := range focalMMRe.FindAllStringSubmatch(text, -1) {
		n, err := strconv.Atoi(m[1])
		if err != nil {
			continue
		}
		if n > 0 && n < 28 {
			return true
		}
	}
	return false
}

func isInteriorOrPortrait(sh Shot, text string) bool {
	fr := strings.ToLower(strings.TrimSpace(sh.Framing))
	if fr == FramingSoloCloseup || fr == FramingSoloMedium || fr == FramingTwoShot {
		return true
	}
	return hasAny(text, "interior", "ballroom", "corridor", "portrait", "close-up", "closeup", "indoor")
}

func hasComposition(text string) bool {
	if hasAny(text, compositionTokens...) {
		return true
	}
	return strings.Contains(text, "foreground") && strings.Contains(text, "midground") && strings.Contains(text, "background")
}

func cameraAxes(text string) []string {
	var axes []string
	if hasAny(text, "locked tripod", "locked-off", "locked off", "static shot", "tripod static") || strings.Contains(text, " static") {
		axes = append(axes, "static")
	}
	if hasAny(text, "dolly-in", "dolly in", "push-in", "push in", "straight dolly") {
		axes = append(axes, "dolly")
	}
	if hasAny(text, "gentle pan", "slow pan") || (strings.Contains(text, " pan") && !strings.Contains(text, "linear pan")) {
		axes = append(axes, "pan")
	}
	if hasAny(text, "handheld micro-breathe", "micro-breathe", "micro breathe", "subtle handheld") {
		axes = append(axes, "handheld")
	}
	return unique(axes)
}

func shotBlob(sh Shot) string {
	return norm(strings.Join([]string{
		sh.Prompt, sh.Lens, sh.Horizon, sh.Composition, sh.KeyLight, sh.CameraAxis, sh.Easing, sh.Framing, sh.Kind,
	}, " "))
}

func episodeBlob(spec EpisodeSpec) string {
	parts := []string{spec.Hook03s, spec.SubtitleMode, spec.Language}
	for _, sh := range spec.Shots {
		parts = append(parts, shotBlob(sh))
	}
	return norm(strings.Join(parts, " "))
}

func fail(rep *Report, code, shot, msg, fix string) {
	rep.Findings = append(rep.Findings, Finding{Code: code, ShotID: shot, Severity: "fail", Message: msg, Fix: fix})
}

func warn(rep *Report, code, shot, msg, fix string) {
	rep.Warnings = append(rep.Warnings, Finding{Code: code, ShotID: shot, Severity: "warn", Message: msg, Fix: fix})
}

func hasAny(text string, needles ...string) bool {
	for _, n := range needles {
		if n != "" && strings.Contains(text, n) {
			return true
		}
	}
	return false
}

func firstMatch(text string, needles ...string) string {
	for _, n := range needles {
		if strings.Contains(text, n) {
			return n
		}
	}
	return ""
}

func unique(in []string) []string {
	seen := map[string]struct{}{}
	var out []string
	for _, s := range in {
		if _, ok := seen[s]; ok {
			continue
		}
		seen[s] = struct{}{}
		out = append(out, s)
	}
	return out
}

func norm(s string) string {
	s = strings.ToLower(s)
	s = strings.ReplaceAll(s, "–", "-")
	s = strings.ReplaceAll(s, "—", "-")
	s = strings.ReplaceAll(s, "’", "'")
	return s
}
