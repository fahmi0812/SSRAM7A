package presets

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"

	"github.com/fahmi0812/SSRAM7A/internal/paths"
	"github.com/fahmi0812/SSRAM7A/registry"
)

const (
	LayerLooks       = "looks"
	LayerCameras     = "cameras"
	LayerLighting    = "lighting"
	LayerTransitions = "transitions"
	LayerCombos      = "combos"

	// OmniBorderlessGuardrail keeps Google Vids Omni from drawing fake film-print
	// frames. Literal stock-print phrases belong in FFmpeg post, not Omni prompts.
	OmniBorderlessGuardrail = "full-bleed borderless frame, no film borders or sprocket holes"
)

var validLayers = map[string]bool{
	LayerLooks: true, LayerCameras: true, LayerLighting: true,
	LayerTransitions: true, LayerCombos: true,
}

var validGenres = map[string]bool{
	"microdrama": true, "ugc": true, "drama-ad": true, "luxury-ad": true,
	"anime": true, "manhwa": true, "explainer": true,
}

var validTransitionCategories = map[string]bool{
	"edit": true, "audio": true, "hybrid": true,
}

// Look is one FFmpeg-verified color and film-grade preset.
type Look struct {
	ID             string   `json:"id"`
	Name           string   `json:"name"`
	PaletteFamily  string   `json:"palette_family"`
	EnergyTag      string   `json:"energy_tag"`
	Mood           string   `json:"mood"`
	UseCases       []string `json:"use_cases"`
	FFmpegVF       string   `json:"ffmpeg_vf"`
	PromptGradeCue string   `json:"prompt_grade_cue"`
	AvoidTells     []string `json:"avoid_tells"`
}

// Camera is one Omni-safe angle, lens, and framing preset.
type Camera struct {
	ID                  string   `json:"id"`
	Name                string   `json:"name"`
	LensMM              int      `json:"lens_mm"`
	ShotSize            string   `json:"shot_size"`
	Angle               string   `json:"angle"`
	MovementAxis        string   `json:"movement_axis"`
	PromptLine1Template string   `json:"prompt_line1_template"`
	BlockingNote        string   `json:"blocking_note"`
	BestForBeats        []string `json:"best_for_beats"`
	AvoidTells          []string `json:"avoid_tells"`
}

// Lighting is one motivated atmosphere preset.
type Lighting struct {
	ID                string   `json:"id"`
	Name              string   `json:"name"`
	KeyMotivation     string   `json:"key_motivation"`
	ColorTempK        int      `json:"color_temp_k"`
	PromptLightingCue string   `json:"prompt_lighting_cue"`
	AvoidTells        []string `json:"avoid_tells"`
}

// Transition is one anti-slop edit rhythm or sound-design move.
type Transition struct {
	ID         string   `json:"id"`
	Name       string   `json:"name"`
	Category   string   `json:"category"`
	TimingSpec string   `json:"timing_spec"`
	AudioRule  string   `json:"audio_rule"`
	WhenToUse  string   `json:"when_to_use"`
	AvoidTells []string `json:"avoid_tells"`
}

// AudioProfile is the combo loudness and ducking contract.
type AudioProfile struct {
	TargetLUFS float64 `json:"target_lufs"`
	BGMDuckDB  float64 `json:"bgm_duck_db"`
	Notes      string  `json:"notes"`
}

// Combo is one cross-genre signature pack.
type Combo struct {
	ID            string            `json:"id"`
	Name          string            `json:"name"`
	Genre         string            `json:"genre"`
	PaletteFamily string            `json:"palette_family"`
	EnergyTag     string            `json:"energy_tag"`
	AspectRatio   string            `json:"aspect_ratio"`
	LookID        string            `json:"look_id"`
	LightingID    string            `json:"lighting_id"`
	BeatCameras   map[string]string `json:"beat_cameras"`
	TransitionIDs []string          `json:"transition_ids"`
	AudioProfile  AudioProfile      `json:"audio_profile"`
	WhyNotGeneric string            `json:"why_not_generic"`
}

// Library is the canonical presets.json payload.
type Library struct {
	SchemaVersion int          `json:"schema_version"`
	Looks         []Look       `json:"looks"`
	Cameras       []Camera     `json:"cameras"`
	Lighting      []Lighting   `json:"lighting"`
	Transitions   []Transition `json:"transitions"`
	Combos        []Combo      `json:"combos"`
}

// Listed is a compact row for ssram preset list.
type Listed struct {
	Layer         string `json:"layer"`
	ID            string `json:"id"`
	Name          string `json:"name"`
	Genre         string `json:"genre,omitempty"`
	PaletteFamily string `json:"palette_family,omitempty"`
	EnergyTag     string `json:"energy_tag,omitempty"`
}

// Hit is a Get() result from any layer.
type Hit struct {
	Layer      string      `json:"layer"`
	ID         string      `json:"id"`
	Look       *Look       `json:"look,omitempty"`
	Camera     *Camera     `json:"camera,omitempty"`
	Lighting   *Lighting   `json:"lighting,omitempty"`
	Transition *Transition `json:"transition,omitempty"`
	Combo      *Combo      `json:"combo,omitempty"`
}

// ResolvedCombo expands a combo into its referenced layer entries.
type ResolvedCombo struct {
	Combo       Combo             `json:"combo"`
	Look        Look              `json:"look"`
	Lighting    Lighting          `json:"lighting"`
	BeatCameras map[string]Camera `json:"beat_cameras"`
	Transitions []Transition      `json:"transitions"`
}

var (
	loadOnce sync.Once
	loaded   *Library
	loadErr  error
)

// DefaultPresetsPath is registry/presets.json under the repo root.
func DefaultPresetsPath(root string) string {
	return filepath.Join(root, "registry", "presets.json")
}

// Load reads the on-disk registry when present, otherwise the embedded copy.
func Load() (*Library, error) {
	loadOnce.Do(func() {
		loaded, loadErr = loadUncached()
	})
	return loaded, loadErr
}

func loadUncached() (*Library, error) {
	if root := paths.Root(); root != "" {
		path := DefaultPresetsPath(root)
		if raw, err := os.ReadFile(path); err == nil {
			return Parse(raw)
		}
	}
	return Parse(registryfs.PresetsJSON)
}

// Parse validates schema_version 1 and the 50-entry contract.
func Parse(raw []byte) (*Library, error) {
	var lib Library
	if err := json.Unmarshal(raw, &lib); err != nil {
		return nil, fmt.Errorf("presets.json: %w", err)
	}
	if err := ValidateLibrary(&lib); err != nil {
		return nil, err
	}
	return &lib, nil
}

// ValidateLibrary enforces counts, unique IDs, and combo references.
func ValidateLibrary(lib *Library) error {
	if lib == nil {
		return fmt.Errorf("presets library is nil")
	}
	if lib.SchemaVersion != 1 {
		return fmt.Errorf("schema_version must be 1")
	}
	if len(lib.Looks) < 12 {
		return fmt.Errorf("presets.json must contain at least 12 looks, got %d", len(lib.Looks))
	}
	if len(lib.Cameras) < 12 {
		return fmt.Errorf("presets.json must contain at least 12 cameras, got %d", len(lib.Cameras))
	}
	if len(lib.Lighting) < 6 {
		return fmt.Errorf("presets.json must contain at least 6 lighting presets, got %d", len(lib.Lighting))
	}
	if len(lib.Transitions) < 8 {
		return fmt.Errorf("presets.json must contain at least 8 transitions, got %d", len(lib.Transitions))
	}
	if len(lib.Combos) < 12 {
		return fmt.Errorf("presets.json must contain at least 12 combos, got %d", len(lib.Combos))
	}

	seen := map[string]string{}
	checkID := func(layer, id string) error {
		id = strings.TrimSpace(id)
		if id == "" {
			return fmt.Errorf("%s entry missing id", layer)
		}
		if prev, ok := seen[id]; ok {
			return fmt.Errorf("duplicate preset id %s in %s and %s", id, prev, layer)
		}
		seen[id] = layer
		return nil
	}
	nonEmpty := func(layer, id, field, value string) error {
		if strings.TrimSpace(value) == "" {
			return fmt.Errorf("%s %s missing %s", layer, id, field)
		}
		return nil
	}
	needTells := func(layer, id string, tells []string) error {
		if len(tells) == 0 {
			return fmt.Errorf("%s %s missing avoid_tells", layer, id)
		}
		for i, t := range tells {
			if strings.TrimSpace(t) == "" {
				return fmt.Errorf("%s %s avoid_tells[%d] is empty", layer, id, i)
			}
		}
		return nil
	}

	lookIDs := map[string]bool{}
	for _, look := range lib.Looks {
		if err := checkID(LayerLooks, look.ID); err != nil {
			return err
		}
		lookIDs[look.ID] = true
		for _, pair := range [][2]string{
			{"name", look.Name}, {"palette_family", look.PaletteFamily}, {"energy_tag", look.EnergyTag},
			{"mood", look.Mood}, {"ffmpeg_vf", look.FFmpegVF}, {"prompt_grade_cue", look.PromptGradeCue},
		} {
			if err := nonEmpty(LayerLooks, look.ID, pair[0], pair[1]); err != nil {
				return err
			}
		}
		if len(look.UseCases) == 0 {
			return fmt.Errorf("look %s missing use_cases", look.ID)
		}
		if err := needTells(LayerLooks, look.ID, look.AvoidTells); err != nil {
			return err
		}
		if !strings.Contains(look.PromptGradeCue, OmniBorderlessGuardrail) {
			return fmt.Errorf("look %s prompt_grade_cue missing Omni borderless guardrail", look.ID)
		}
	}

	cameraIDs := map[string]bool{}
	for _, cam := range lib.Cameras {
		if err := checkID(LayerCameras, cam.ID); err != nil {
			return err
		}
		cameraIDs[cam.ID] = true
		if cam.LensMM <= 0 {
			return fmt.Errorf("camera %s lens_mm must be > 0", cam.ID)
		}
		for _, pair := range [][2]string{
			{"name", cam.Name}, {"shot_size", cam.ShotSize}, {"angle", cam.Angle},
			{"movement_axis", cam.MovementAxis}, {"prompt_line1_template", cam.PromptLine1Template},
			{"blocking_note", cam.BlockingNote},
		} {
			if err := nonEmpty(LayerCameras, cam.ID, pair[0], pair[1]); err != nil {
				return err
			}
		}
		if len(cam.BestForBeats) == 0 {
			return fmt.Errorf("camera %s missing best_for_beats", cam.ID)
		}
		if err := needTells(LayerCameras, cam.ID, cam.AvoidTells); err != nil {
			return err
		}
	}

	lightingIDs := map[string]bool{}
	for _, lit := range lib.Lighting {
		if err := checkID(LayerLighting, lit.ID); err != nil {
			return err
		}
		lightingIDs[lit.ID] = true
		if lit.ColorTempK <= 0 {
			return fmt.Errorf("lighting %s color_temp_k must be > 0", lit.ID)
		}
		for _, pair := range [][2]string{
			{"name", lit.Name}, {"key_motivation", lit.KeyMotivation}, {"prompt_lighting_cue", lit.PromptLightingCue},
		} {
			if err := nonEmpty(LayerLighting, lit.ID, pair[0], pair[1]); err != nil {
				return err
			}
		}
		if err := needTells(LayerLighting, lit.ID, lit.AvoidTells); err != nil {
			return err
		}
	}

	transitionIDs := map[string]bool{}
	for _, tr := range lib.Transitions {
		if err := checkID(LayerTransitions, tr.ID); err != nil {
			return err
		}
		transitionIDs[tr.ID] = true
		if !validTransitionCategories[tr.Category] {
			return fmt.Errorf("transition %s has invalid category %q", tr.ID, tr.Category)
		}
		for _, pair := range [][2]string{
			{"name", tr.Name}, {"timing_spec", tr.TimingSpec}, {"audio_rule", tr.AudioRule}, {"when_to_use", tr.WhenToUse},
		} {
			if err := nonEmpty(LayerTransitions, tr.ID, pair[0], pair[1]); err != nil {
				return err
			}
		}
		if err := needTells(LayerTransitions, tr.ID, tr.AvoidTells); err != nil {
			return err
		}
	}

	for _, combo := range lib.Combos {
		if err := checkID(LayerCombos, combo.ID); err != nil {
			return err
		}
		if !validGenres[combo.Genre] {
			return fmt.Errorf("combo %s has invalid genre %q", combo.ID, combo.Genre)
		}
		for _, pair := range [][2]string{
			{"name", combo.Name}, {"palette_family", combo.PaletteFamily}, {"energy_tag", combo.EnergyTag},
			{"aspect_ratio", combo.AspectRatio}, {"look_id", combo.LookID}, {"lighting_id", combo.LightingID},
			{"why_not_generic", combo.WhyNotGeneric}, {"audio_profile.notes", combo.AudioProfile.Notes},
		} {
			if err := nonEmpty(LayerCombos, combo.ID, pair[0], pair[1]); err != nil {
				return err
			}
		}
		if !lookIDs[combo.LookID] {
			return fmt.Errorf("combo %s references unknown look_id %q", combo.ID, combo.LookID)
		}
		if !lightingIDs[combo.LightingID] {
			return fmt.Errorf("combo %s references unknown lighting_id %q", combo.ID, combo.LightingID)
		}
		if len(combo.BeatCameras) == 0 {
			return fmt.Errorf("combo %s missing beat_cameras", combo.ID)
		}
		for beat, camID := range combo.BeatCameras {
			if strings.TrimSpace(beat) == "" || strings.TrimSpace(camID) == "" {
				return fmt.Errorf("combo %s has empty beat_cameras entry", combo.ID)
			}
			if !cameraIDs[camID] {
				return fmt.Errorf("combo %s beat %s references unknown camera_id %q", combo.ID, beat, camID)
			}
		}
		if len(combo.TransitionIDs) == 0 {
			return fmt.Errorf("combo %s missing transition_ids", combo.ID)
		}
		for _, tid := range combo.TransitionIDs {
			if !transitionIDs[tid] {
				return fmt.Errorf("combo %s references unknown transition_id %q", combo.ID, tid)
			}
		}
	}
	return nil
}

// List returns compact rows, optionally filtered by layer and combo genre.
func List(layer, genre string) ([]Listed, error) {
	lib, err := Load()
	if err != nil {
		return nil, err
	}
	layer = strings.ToLower(strings.TrimSpace(layer))
	genre = strings.ToLower(strings.TrimSpace(genre))
	if layer != "" && !validLayers[layer] {
		return nil, fmt.Errorf("unknown layer %q (use looks|cameras|lighting|transitions|combos)", layer)
	}
	if genre != "" && !validGenres[genre] {
		return nil, fmt.Errorf("unknown genre %q", genre)
	}
	var out []Listed
	appendLayer := func(name string) bool { return layer == "" || layer == name }
	if genre != "" && layer == "" {
		layer = LayerCombos
	}
	if appendLayer(LayerLooks) {
		for _, look := range lib.Looks {
			out = append(out, Listed{Layer: LayerLooks, ID: look.ID, Name: look.Name, PaletteFamily: look.PaletteFamily, EnergyTag: look.EnergyTag})
		}
	}
	if appendLayer(LayerCameras) {
		for _, cam := range lib.Cameras {
			out = append(out, Listed{Layer: LayerCameras, ID: cam.ID, Name: cam.Name})
		}
	}
	if appendLayer(LayerLighting) {
		for _, lit := range lib.Lighting {
			out = append(out, Listed{Layer: LayerLighting, ID: lit.ID, Name: lit.Name})
		}
	}
	if appendLayer(LayerTransitions) {
		for _, tr := range lib.Transitions {
			out = append(out, Listed{Layer: LayerTransitions, ID: tr.ID, Name: tr.Name})
		}
	}
	if appendLayer(LayerCombos) {
		for _, combo := range lib.Combos {
			if genre != "" && combo.Genre != genre {
				continue
			}
			out = append(out, Listed{
				Layer: LayerCombos, ID: combo.ID, Name: combo.Name, Genre: combo.Genre,
				PaletteFamily: combo.PaletteFamily, EnergyTag: combo.EnergyTag,
			})
		}
	}
	return out, nil
}

// Get finds a preset by id across every layer.
func Get(id string) (*Hit, error) {
	lib, err := Load()
	if err != nil {
		return nil, err
	}
	id = strings.TrimSpace(id)
	if id == "" {
		return nil, fmt.Errorf("preset id required")
	}
	for i := range lib.Looks {
		if lib.Looks[i].ID == id {
			look := lib.Looks[i]
			return &Hit{Layer: LayerLooks, ID: id, Look: &look}, nil
		}
	}
	for i := range lib.Cameras {
		if lib.Cameras[i].ID == id {
			cam := lib.Cameras[i]
			return &Hit{Layer: LayerCameras, ID: id, Camera: &cam}, nil
		}
	}
	for i := range lib.Lighting {
		if lib.Lighting[i].ID == id {
			lit := lib.Lighting[i]
			return &Hit{Layer: LayerLighting, ID: id, Lighting: &lit}, nil
		}
	}
	for i := range lib.Transitions {
		if lib.Transitions[i].ID == id {
			tr := lib.Transitions[i]
			return &Hit{Layer: LayerTransitions, ID: id, Transition: &tr}, nil
		}
	}
	for i := range lib.Combos {
		if lib.Combos[i].ID == id {
			combo := lib.Combos[i]
			return &Hit{Layer: LayerCombos, ID: id, Combo: &combo}, nil
		}
	}
	return nil, fmt.Errorf("unknown preset id %q", id)
}

// ResolveCombo expands look, lighting, beat cameras, and transitions.
func ResolveCombo(id string) (*ResolvedCombo, error) {
	lib, err := Load()
	if err != nil {
		return nil, err
	}
	id = strings.TrimSpace(id)
	var combo *Combo
	for i := range lib.Combos {
		if lib.Combos[i].ID == id {
			c := lib.Combos[i]
			combo = &c
			break
		}
	}
	if combo == nil {
		return nil, fmt.Errorf("unknown combo id %q", id)
	}
	look, err := lookupLook(lib, combo.LookID)
	if err != nil {
		return nil, err
	}
	lit, err := lookupLighting(lib, combo.LightingID)
	if err != nil {
		return nil, err
	}
	beats := map[string]Camera{}
	keys := make([]string, 0, len(combo.BeatCameras))
	for beat := range combo.BeatCameras {
		keys = append(keys, beat)
	}
	sort.Strings(keys)
	for _, beat := range keys {
		cam, err := lookupCamera(lib, combo.BeatCameras[beat])
		if err != nil {
			return nil, err
		}
		beats[beat] = cam
	}
	var transitions []Transition
	for _, tid := range combo.TransitionIDs {
		tr, err := lookupTransition(lib, tid)
		if err != nil {
			return nil, err
		}
		transitions = append(transitions, tr)
	}
	return &ResolvedCombo{Combo: *combo, Look: look, Lighting: lit, BeatCameras: beats, Transitions: transitions}, nil
}

// Suggest picks a genre combo that avoids avoidIDs and prefers contrasting palette/energy.
func Suggest(genre string, avoidIDs []string) (*Combo, error) {
	lib, err := Load()
	if err != nil {
		return nil, err
	}
	genre = strings.ToLower(strings.TrimSpace(genre))
	if genre == "" {
		return nil, fmt.Errorf("genre required")
	}
	if !validGenres[genre] {
		return nil, fmt.Errorf("unknown genre %q", genre)
	}
	avoid := map[string]bool{}
	avoidedPalettes := map[string]bool{}
	avoidedEnergy := map[string]bool{}
	for _, raw := range avoidIDs {
		id := strings.TrimSpace(raw)
		if id == "" {
			continue
		}
		avoid[id] = true
		if combo := comboByID(lib, id); combo != nil {
			avoidedPalettes[combo.PaletteFamily] = true
			avoidedEnergy[combo.EnergyTag] = true
		}
	}
	var candidates []Combo
	for _, combo := range lib.Combos {
		if combo.Genre != genre {
			continue
		}
		if avoid[combo.ID] {
			continue
		}
		candidates = append(candidates, combo)
	}
	if len(candidates) == 0 {
		return nil, fmt.Errorf("no remaining %s combo after excluding avoided ids", genre)
	}
	best := candidates[0]
	bestScore := suggestScore(best, avoidedPalettes, avoidedEnergy)
	for _, combo := range candidates[1:] {
		score := suggestScore(combo, avoidedPalettes, avoidedEnergy)
		if score > bestScore {
			best = combo
			bestScore = score
		}
	}
	return &best, nil
}

func suggestScore(combo Combo, avoidedPalettes, avoidedEnergy map[string]bool) int {
	score := 0
	if len(avoidedPalettes) == 0 || !avoidedPalettes[combo.PaletteFamily] {
		score += 2
	}
	if len(avoidedEnergy) == 0 || !avoidedEnergy[combo.EnergyTag] {
		score += 2
	}
	return score
}

// WithOmniBorderlessGuardrail appends the Omni frame guardrail when it is absent.
func WithOmniBorderlessGuardrail(prompt string) string {
	prompt = strings.TrimSpace(prompt)
	if prompt == "" {
		return OmniBorderlessGuardrail
	}
	if strings.Contains(strings.ToLower(prompt), strings.ToLower(OmniBorderlessGuardrail)) {
		return prompt
	}
	return prompt + ", " + OmniBorderlessGuardrail
}

// LookByID returns a look preset.
func LookByID(id string) (*Look, error) {
	lib, err := Load()
	if err != nil {
		return nil, err
	}
	look, err := lookupLook(lib, strings.TrimSpace(id))
	if err != nil {
		return nil, err
	}
	return &look, nil
}

// HasID reports whether id exists in the given layer.
func HasID(layer, id string) bool {
	lib, err := Load()
	if err != nil {
		return false
	}
	id = strings.TrimSpace(id)
	switch strings.ToLower(strings.TrimSpace(layer)) {
	case LayerLooks:
		_, err := lookupLook(lib, id)
		return err == nil
	case LayerCameras:
		_, err := lookupCamera(lib, id)
		return err == nil
	case LayerLighting:
		_, err := lookupLighting(lib, id)
		return err == nil
	case LayerTransitions:
		_, err := lookupTransition(lib, id)
		return err == nil
	case LayerCombos:
		return comboByID(lib, id) != nil
	default:
		return false
	}
}

// ResolveRenderLook returns the ffmpeg_vf to apply. lookID overrides combo's default look.
func ResolveRenderLook(comboID, lookID string) (resolvedLookID, vf string, err error) {
	comboID = strings.TrimSpace(comboID)
	lookID = strings.TrimSpace(lookID)
	if comboID == "" && lookID == "" {
		return "", "", nil
	}
	if comboID != "" {
		resolved, rerr := ResolveCombo(comboID)
		if rerr != nil {
			return "", "", rerr
		}
		if lookID == "" {
			return resolved.Look.ID, resolved.Look.FFmpegVF, nil
		}
	}
	look, lerr := LookByID(lookID)
	if lerr != nil {
		return "", "", lerr
	}
	return look.ID, look.FFmpegVF, nil
}

func comboByID(lib *Library, id string) *Combo {
	for i := range lib.Combos {
		if lib.Combos[i].ID == id {
			return &lib.Combos[i]
		}
	}
	return nil
}

func lookupLook(lib *Library, id string) (Look, error) {
	for _, look := range lib.Looks {
		if look.ID == id {
			return look, nil
		}
	}
	return Look{}, fmt.Errorf("unknown look id %q", id)
}

func lookupCamera(lib *Library, id string) (Camera, error) {
	for _, cam := range lib.Cameras {
		if cam.ID == id {
			return cam, nil
		}
	}
	return Camera{}, fmt.Errorf("unknown camera id %q", id)
}

func lookupLighting(lib *Library, id string) (Lighting, error) {
	for _, lit := range lib.Lighting {
		if lit.ID == id {
			return lit, nil
		}
	}
	return Lighting{}, fmt.Errorf("unknown lighting id %q", id)
}

func lookupTransition(lib *Library, id string) (Transition, error) {
	for _, tr := range lib.Transitions {
		if tr.ID == id {
			return tr, nil
		}
	}
	return Transition{}, fmt.Errorf("unknown transition id %q", id)
}
