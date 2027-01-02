package microdrama

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/presets"
)

var (
	primeLensRe   = regexp.MustCompile(`\b(35|50|85)\s*mm\b`)
	focalMMRe     = regexp.MustCompile(`\b(\d{1,3})\s*mm\b`)
	apertureRe    = regexp.MustCompile(`\bf\s*/?\s*(\d+(?:\.\d+)?)\b`)
	bokehAperture         = regexp.MustCompile(`\bf\s*/?\s*(1\.8|1\.9|2(?:\.0)?)\b`)
	hexColorSwatchRe      = regexp.MustCompile(`^#[0-9a-fA-F]{6}$`)
	incidentalSheetPropRe = regexp.MustCompile(`(?i)\b(smartphone|phone|lanyard|id\s+badge|coffee\s+cup|mug|tote\s+bag|handbag)\b`)
	selfieContextRe       = regexp.MustCompile(`(?i)\bselfie\b`)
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

// Lint runs OPTICS-01..04, MICRODRAMA-01..03, LOC-01, ASSET-01, PROMPT-01, and DRAMA-04 fail-closed.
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
	lintLocations(&rep, spec)
	lintAssets(&rep, spec)
	lintPromptCraft(&rep, spec)
	lintDramaArc(&rep, spec)
	lintPresets(&rep, spec)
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
	mode := spec.resolvedFormatMode()
	if mode != FormatModeStandalone && mode != FormatModeSerialized {
		fail(rep, "MICRODRAMA-01", "", fmt.Sprintf("format_mode %q is invalid", spec.FormatMode), "Set format_mode to \"standalone\" or \"serialized\" (omit format_mode to keep serialized).")
	}
	lintDuration(rep, spec.TargetDurationSec, mode)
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

func lintDuration(rep *Report, dur float64, mode string) {
	standalone := mode == FormatModeStandalone
	target := "60-90s"
	if standalone {
		target = "22-45s"
	}
	if dur >= HardFailDuration {
		fail(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f >= 180s hard-fails Instagram non-follower reach", dur), fmt.Sprintf("Keep the episode under 180s; target %s.", target))
		return
	}
	if standalone {
		if dur < StandaloneDurationMin || dur > StandaloneDurationMax {
			warn(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f is outside the 22-45s standalone target window", dur), "Aim for 22-45s standalone IG Reels Little Movies.")
		}
		return
	}
	if dur < MinDurationSec || dur > MaxDurationSec {
		fail(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f is outside [45, 179]", dur), "Set target_duration_sec between 45 and 179; aim for 60-90s.")
	} else if dur < TargetDurationMin || dur > TargetDurationMax {
		warn(rep, "MICRODRAMA-01", "", fmt.Sprintf("target_duration_sec %.0f is outside the 60-90s target window", dur), "Aim for 60-90s serialized runtime.")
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
		lintMultiCharacterBlocking(rep, sh, id)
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

var facialMuscleAntiPatterns = []string{
	"furrowed brow",
	"furrow brow",
	"left lip twitch",
	"eyebrow twitch",
	"twitching eyebrow",
	"mouth corners up",
	"nostrils flare",
	"widen eyes",
	"clenched eyelids",
}

var imageSlopTells = []string{
	"flat fill",
	"waxy skin",
	"plasticky skin",
	"oversharpened",
	"deep focus",
	"cyberpunk neon",
	"neon cyberpunk",
}

var shotSizePhrases = []string{
	"extreme close-up",
	"extreme closeup",
	"extreme wide",
	"medium close-up",
	"medium closeup",
	"wide shot",
	"medium shot",
	"close-up",
	"closeup",
}

var shotSizeCodes = []string{"ews", "mcu", "ecu", "ws", "ms", "cu"}

var shotAnglePhrases = []string{
	"three-quarter",
	"three quarter",
	"eye-level",
	"eye level",
	"low angle",
	"low-angle",
	"high angle",
	"high-angle",
	"over-the-shoulder",
	"over the shoulder",
	"dutch",
}

var shotAngleCodes = []string{"3/4", "ots"}

var shotAngleFields = []string{
	"three-quarter",
	"three quarter",
	"3/4",
	"eye-level",
	"eye level",
	"low",
	"low angle",
	"low-angle",
	"high",
	"high angle",
	"high-angle",
	"over-the-shoulder",
	"over the shoulder",
	"ots",
	"dutch",
}

func lintLocations(rep *Report, spec EpisodeSpec) {
	if len(spec.Locations) == 0 {
		if spec.StrictV2 {
			fail(rep, "LOC-01", "", "strict_v2 requires at least one 4-check location asset", "Add locations[] with ref_image, reverse_180_ref, motivated_light, anchor_object, and three_quarter_angle: true.")
		} else {
			warn(rep, "LOC-01", "", "no locations[] defined (legacy manifest); ~70% of video quality comes from a 4-check location still", "Add locations[] with motivated_light, anchor_object, three_quarter_angle: true, and reverse_180_ref.")
		}
		return
	}
	locIDs := map[string]struct{}{}
	for _, loc := range spec.Locations {
		id := strings.TrimSpace(loc.ID)
		if id != "" {
			locIDs[id] = struct{}{}
		}
		if strings.TrimSpace(loc.RefImage) == "" {
			fail(rep, "LOC-01", id, "missing primary location ref_image", "Lock a primary location still and set ref_image.")
		}
		if strings.TrimSpace(loc.MotivatedLight) == "" {
			fail(rep, "LOC-01", id, "missing motivated_light (check 1/4)", "Specify one clear motivated light source (window, chandelier, neon sign, lamp).")
		}
		if strings.TrimSpace(loc.AnchorObject) == "" {
			fail(rep, "LOC-01", id, "missing anchor_object (check 2/4)", "Name one large blocking anchor object (table, bar, sofa, doorway) for actors to interact with.")
		}
		if !loc.ThreeQuarterAngle {
			fail(rep, "LOC-01", id, "three_quarter_angle is false (check 3/4)", "Shoot the location at a three-quarter angle for depth; avoid flat head-on walls.")
		}
		if strings.TrimSpace(loc.Reverse180Ref) == "" {
			fail(rep, "LOC-01", id, "missing reverse_180_ref (check 4/4)", "Generate a 180-degree reverse angle still so backgrounds stay consistent across dialogue cuts.")
		}
	}
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		locID := strings.TrimSpace(sh.LocationID)
		if locID == "" {
			continue
		}
		if _, ok := locIDs[locID]; !ok {
			fail(rep, "LOC-01", id, fmt.Sprintf("unknown location_id %q", locID), "Reference only locations[].id values.")
		}
	}
}

func lintAssets(rep *Report, spec EpisodeSpec) {
	propCounts := map[string]int{}
	for _, sh := range spec.Shots {
		for _, pid := range sh.Props {
			pid = strings.TrimSpace(pid)
			if pid == "" {
				continue
			}
			propCounts[pid]++
		}
	}
	propByID := map[string]PropAsset{}
	for _, p := range spec.Props {
		id := strings.TrimSpace(p.ID)
		if id == "" {
			continue
		}
		propByID[id] = p
	}
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		for _, pid := range sh.Props {
			pid = strings.TrimSpace(pid)
			if pid == "" {
				continue
			}
			if _, ok := propByID[pid]; !ok {
				fail(rep, "ASSET-01", id, fmt.Sprintf("unknown prop id %q", pid), "Declare recurring props in props[] with ref_image and owner.")
			}
		}
	}
	for _, p := range spec.Props {
		id := strings.TrimSpace(p.ID)
		uses := p.AppearanceCount
		if propCounts[id] > uses {
			uses = propCounts[id]
		}
		if uses > 2 && strings.TrimSpace(p.RefImage) == "" {
			fail(rep, "ASSET-01", id, "prop appears in >2 shots without locked ref_image", "Lock a dedicated still asset (@prop) for any prop appearing in more than 2 shots.")
		}
		if uses > 2 && strings.TrimSpace(p.Owner) == "" {
			fail(rep, "ASSET-01", id, "recurring prop missing owner role", "State which character owns/handles the prop so orientation and handoffs stay consistent.")
		}
	}
	for _, c := range spec.Cast {
		if spec.StrictV2 && (!c.CharacterSheet3Panel || !c.NeckCropFullBody) {
			warn(rep, "ASSET-01", c.ID, "recommend 3-panel dark-gray character sheet with neck-cropped full-body panel + 10s Video/Voice ID", "Set character_sheet_3panel: true, neck_crop_full_body: true, and video_id_ref for locked identity.")
		}
		lintCastColorSwatches(rep, c)
		lintCastSheetPropHygiene(rep, c)
	}
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		blob := shotBlob(sh)
		if trap := firstMatch(blob, antiAnomalyPropTraps...); trap != "" {
			warn(rep, "ASSET-01", id, fmt.Sprintf("high-anomaly prop interaction detected (%s)", trap), "Anchor hands firmly to simple single-geometry props; avoid two-sided smartphone screens and eating or drinking near the mouth.")
		}
	}
}

func lintCastColorSwatches(rep *Report, c CastMember) {
	if len(c.ColorSwatches) == 0 {
		return
	}
	var bad []string
	for _, raw := range c.ColorSwatches {
		s := strings.TrimSpace(raw)
		if !hexColorSwatchRe.MatchString(s) {
			bad = append(bad, raw)
		}
	}
	if len(bad) > 0 {
		warn(rep, "ASSET-01", c.ID, fmt.Sprintf("color_swatches contains malformed hex value(s): %s", strings.Join(bad, ", ")), "Use exact 6-digit #RRGGBB hex codes (4-6 swatches per character) to lock skin, hair, and wardrobe colors.")
	}
	if len(c.ColorSwatches) < 4 || len(c.ColorSwatches) > 6 {
		warn(rep, "ASSET-01", c.ID, fmt.Sprintf("color_swatches has %d entries; lock 4-6 #RRGGBB swatches per character", len(c.ColorSwatches)), "Define 4-6 #RRGGBB hex swatches (skin undertone, hair, primary/secondary garment, accent) to prevent multi-episode color drift.")
	}
}

func lintCastSheetPropHygiene(rep *Report, c CastMember) {
	text := strings.TrimSpace(c.WardrobeAnchor + " " + c.SheetNotes)
	if text == "" || selfieContextRe.MatchString(text) {
		return
	}
	if m := incidentalSheetPropRe.FindString(text); m != "" {
		warn(rep, "ASSET-01", c.ID, fmt.Sprintf("incidental handheld prop (%s) detected on character sheet/wardrobe description without selfie context", strings.ToLower(m)), "Strip incidental handheld props (phone, lanyard, ID badge, cup/mug, bag) from character base sheets and wardrobe assets unless explicitly a selfie pose.")
	}
}

func lintPromptCraft(rep *Report, spec EpisodeSpec) {
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		blob := shotBlob(sh)
		if trap := firstMatch(blob, facialMuscleAntiPatterns...); trap != "" {
			fail(rep, "PROMPT-01", id, fmt.Sprintf("facial-muscle micromanagement detected (%s)", trap), "Direct via emotional context/subtext (what just happened and what the character is hiding), not facial muscle coordinates.")
		}
		if trap := firstMatch(blob, imageSlopTells...); trap != "" {
			fail(rep, "PROMPT-01", id, fmt.Sprintf("AI image slop tell detected (%s)", trap), "Remove AI slop aesthetic; use Soul Cinema / Seedream 5.5 natural skin pores, motivated single key, and shallow DOF.")
		}
		if trap := filmPrintBorderTrigger(blob); trap != "" {
			fail(rep, "PROMPT-01", id, fmt.Sprintf("literal physical print-border trigger detected (%s)", trap), "Use full-bleed borderless frame, no film borders or sprocket holes in Omni prompts and apply film-stock grade in FFmpeg post.")
		}
		if strings.ToLower(strings.TrimSpace(sh.Kind)) == KindOmniVideo {
			if trap := bareFilmGrainBorderTrigger(blob); trap != "" {
				warn(rep, "PROMPT-01", id, fmt.Sprintf("bare film-grain cue in Omni prompt (%s) can trigger a fake 50mm top film border in Google Flow/Vids", trap), `Add "full-bleed borderless frame, no film borders" to Omni prompts and apply film grain in FFmpeg post.`)
			}
			if trap := unguardedSpinTurnTrigger(blob); trap != "" {
				warn(rep, "PROMPT-01", id, fmt.Sprintf("full spin/turnaround cue (%s) without continuous frame-by-frame turn guard risks jump-cut face swaps", trap), `Specify continuous frame-by-frame rotation (front -> 3/4 -> side -> back), explicitly ban jump cuts, and describe cloth/hair inertia settle.`)
			}
		}
		line1 := firstLineOrSentence(sh.Prompt)
		hasSize := hasShotSize(sh.ShotSize) || hasShotSize(line1)
		hasAngle := hasShotAngleField(sh.Angle) || hasShotAnglePrompt(line1)
		if !hasSize || !hasAngle {
			if spec.StrictV2 {
				fail(rep, "PROMPT-01", id, "missing Line-1 Size + Angle + Lens specification", "Start shot with shot_size + angle + prime lens (e.g., '50mm MCU, three-quarter').")
			} else {
				warn(rep, "PROMPT-01", id, "missing Line-1 Size + Angle + Lens specification", "Start shot with shot_size + angle + prime lens (e.g., '50mm MCU, three-quarter').")
			}
		}
		if spec.StrictV2 && len(sh.Characters) > 0 && strings.TrimSpace(sh.EmotionalSubtext) == "" {
			warn(rep, "PROMPT-01", id, "character shot missing emotional_subtext", "Add emotional_subtext describing inner motivation/conflict instead of face-muscle cues.")
		}
	}
}

func lintDramaArc(rep *Report, spec EpisodeSpec) {
	if spec.DramaArc == nil {
		if spec.StrictV2 {
			fail(rep, "DRAMA-04", "", "strict_v2 requires drama_arc (4-part viral structure + music_dead_stop_shot)", "Add drama_arc with hook_peak, context_trope, escalation_twist, cliffhanger, and music_dead_stop_shot.")
		} else {
			warn(rep, "DRAMA-04", "", "no drama_arc defined (legacy manifest)", "Add 4-part drama_arc and music_dead_stop_shot for maximum vertical retention.")
		}
		return
	}
	arc := spec.DramaArc
	if strings.TrimSpace(arc.HookPeak) == "" {
		fail(rep, "DRAMA-04", "", "drama_arc missing hook_peak", "Write the 0-3s hook peak beat.")
	}
	if strings.TrimSpace(arc.ContextTrope) == "" {
		fail(rep, "DRAMA-04", "", "drama_arc missing context_trope", "Name the context/trope that orients the viewer after the hook.")
	}
	if strings.TrimSpace(arc.EscalationTwist) == "" {
		fail(rep, "DRAMA-04", "", "drama_arc missing escalation_twist", "Write the escalation/twist that raises the stakes.")
	}
	if strings.TrimSpace(arc.Cliffhanger) == "" {
		fail(rep, "DRAMA-04", "", "drama_arc missing cliffhanger", "End on a cliffhanger that forces the next episode.")
	}
	dead := strings.TrimSpace(arc.MusicDeadStopShot)
	if dead == "" || !shotIDExists(spec, dead) {
		fail(rep, "DRAMA-04", "", "music_dead_stop_shot must reference an existing shot id", "Pick the climax reaction/dialogue shot where background music drops dead-silent.")
	}
}

func shotIDExists(spec EpisodeSpec, id string) bool {
	for _, sh := range spec.Shots {
		if strings.TrimSpace(sh.ID) == id {
			return true
		}
	}
	return false
}

func firstLineOrSentence(prompt string) string {
	prompt = strings.TrimSpace(prompt)
	if prompt == "" {
		return ""
	}
	if i := strings.IndexAny(prompt, "\r\n"); i >= 0 {
		prompt = prompt[:i]
	}
	if i := strings.Index(prompt, "."); i >= 0 {
		prompt = prompt[:i]
	}
	return norm(strings.TrimSpace(prompt))
}

func hasShotSize(text string) bool {
	text = norm(strings.TrimSpace(text))
	if text == "" {
		return false
	}
	if hasAny(text, shotSizePhrases...) {
		return true
	}
	return hasWordCode(text, shotSizeCodes...)
}

func hasShotAngleField(text string) bool {
	text = norm(strings.TrimSpace(text))
	if text == "" {
		return false
	}
	for _, a := range shotAngleFields {
		if text == a {
			return true
		}
	}
	return hasShotAnglePrompt(text)
}

func hasShotAnglePrompt(text string) bool {
	text = norm(strings.TrimSpace(text))
	if text == "" {
		return false
	}
	if hasAny(text, shotAnglePhrases...) {
		return true
	}
	return hasWordCode(text, shotAngleCodes...)
}

func hasWordCode(text string, codes ...string) bool {
	for _, code := range codes {
		if code == "" {
			continue
		}
		re := regexp.MustCompile(`\b` + regexp.QuoteMeta(code) + `\b`)
		if re.MatchString(text) {
			return true
		}
	}
	return false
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

var filmPrintBorderTriggers = []string{
	"kodak gold 200 print",
	"kodak print",
	"film print border",
	"sprocket holes",
	"polaroid frame",
}

var filmPrintBorderNegations = []string{
	"no film borders",
	"no film border",
	"no sprocket",
	"no sprocket holes",
}

var threePersonWideTokens = []string{
	"three-person wide",
	"3-person wide",
	"three person wide",
	"3 person wide",
	"three-person row",
	"3-person row",
	"three people standing in a row",
	"3 people standing in a row",
	"three faces share",
	"3 faces share",
	"three characters standing",
	"3 characters standing",
	"wide row of three",
	"wide three-shot",
	"three-shot wide",
}

var multiSpeakerTokens = []string{
	"both speak",
	"both talking",
	"both characters speak",
	"talking at once",
	"talking over each other",
	"speak at the same time",
	"speaking at the same time",
	"simultaneous dialogue",
	"simultaneous speech",
	"multiple speakers",
	"overlapping dialogue",
	"two people talking at once",
}

var antiAnomalyPropTraps = []string{
	"two-sided smartphone",
	"phone screen facing both",
	"eating near mouth",
	"drinking from glass",
	"sipping cup",
}

func filmPrintBorderTrigger(text string) string {
	trap := firstMatch(text, filmPrintBorderTriggers...)
	if trap == "" {
		return ""
	}
	if hasAny(text, filmPrintBorderNegations...) {
		return ""
	}
	return trap
}

var bareFilmGrainTriggers = []string{
	"35mm film grain",
	"35mm grain",
	"film grain",
}

var borderlessGuardTokens = []string{
	"borderless",
	"no film border",
}

var spinTurnTriggers = []string{
	"360 turn",
	"360-degree turn",
	"360 degree turn",
	"360° turn",
	"360° spin",
	"360 spin",
	"spins 360",
	"full spin",
	"full turnaround",
	"turn around 360",
}

var continuousTurnGuards = []string{
	"continuous rotation",
	"frame-by-frame",
	"frame by frame",
	"no jump cut",
	"without jump cut",
	"ban jump cut",
	"one-take",
	"single take",
	"unbroken turn",
}

func bareFilmGrainBorderTrigger(text string) string {
	trap := firstMatch(text, bareFilmGrainTriggers...)
	if trap == "" {
		return ""
	}
	if hasAny(text, borderlessGuardTokens...) {
		return ""
	}
	return trap
}

func unguardedSpinTurnTrigger(text string) string {
	trap := firstMatch(text, spinTurnTriggers...)
	if trap == "" {
		return ""
	}
	if hasAny(text, continuousTurnGuards...) {
		return ""
	}
	return trap
}

func lintMultiCharacterBlocking(rep *Report, sh Shot, id string) {
	if len(sh.Characters) < 2 && strings.ToLower(strings.TrimSpace(sh.Framing)) != FramingTwoShot {
		return
	}
	text := shotBlob(sh)
	fix := "Cap multi-character coverage at a 2-person medium-wide (35mm) plus an optional blurred foreground shoulder of a 3rd person; keep strictly 1 speaker per multi-character shot."
	if trap := firstMatch(text, threePersonWideTokens...); trap != "" {
		warn(rep, "MICRODRAMA-02", id, fmt.Sprintf("multi-character shot implies a 3-person wide row (%s)", trap), fix)
	}
	if trap := firstMatch(text, multiSpeakerTokens...); trap != "" {
		warn(rep, "MICRODRAMA-02", id, fmt.Sprintf("multi-character shot implies multiple simultaneous speakers (%s)", trap), fix)
	}
}

func lintPresets(rep *Report, spec EpisodeSpec) {
	check := func(layer, id, shot, field string) {
		id = strings.TrimSpace(id)
		if id == "" {
			return
		}
		if _, err := presets.Load(); err != nil {
			fail(rep, "PRESET-01", shot, fmt.Sprintf("cannot load registry/presets.json: %v", err), "Restore registry/presets.json so optional preset IDs can be validated.")
			return
		}
		if !presets.HasID(layer, id) {
			fail(rep, "PRESET-01", shot, fmt.Sprintf("unknown %s %q", field, id), fmt.Sprintf("Use a %s id from registry/presets.json, or omit %s.", layer, field))
		}
	}
	check(presets.LayerCombos, spec.PresetCombo, "", "preset_combo")
	check(presets.LayerLooks, spec.LookPreset, "", "look_preset")
	check(presets.LayerLighting, spec.LightingPreset, "", "lighting_preset")
	for i, sh := range spec.Shots {
		id := shotLabel(sh, i)
		check(presets.LayerCameras, sh.CameraPreset, id, "camera_preset")
		check(presets.LayerTransitions, sh.TransitionPreset, id, "transition_preset")
	}
}
