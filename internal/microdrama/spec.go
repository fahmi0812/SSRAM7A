package microdrama

import (
	"encoding/json"
	"fmt"
	"os"
	"strings"
)

// Gate IDs advertised by grokbot harness compilation and ssram drama lint.
var Gates = []string{
	"OPTICS-01",
	"OPTICS-02",
	"OPTICS-03",
	"OPTICS-04",
	"MICRODRAMA-01",
	"MICRODRAMA-02",
	"MICRODRAMA-03",
	"LOC-01",
	"ASSET-01",
	"PROMPT-01",
	"DRAMA-04",
}

const (
	AspectVertical        = "9:16"
	BrandStudioZXZ        = "studiozxz"
	LanguageEnglish       = "en"
	SubtitleCleanEN       = "clean_en_only"
	KindStill             = "still"
	KindOmniVideo         = "omni_video"
	FramingSoloCloseup    = "solo_closeup"
	FramingSoloMedium     = "solo_medium"
	FramingTwoShot        = "two_shot"
	FramingEstablishing   = "establishing"
	MaxOmniCharacters     = 2
	MaxOmniRefImages      = 6
	MinSoloRatio          = 0.70
	MinDurationSec        = 45.0
	MaxDurationSec        = 179.0
	TargetDurationMin     = 60.0
	TargetDurationMax     = 90.0
	HardFailDuration      = 180.0
	FormatModeStandalone  = "standalone"
	FormatModeSerialized  = "serialized"
	StandaloneDurationMin = 22.0
	StandaloneDurationMax = 45.0
)

// EpisodeSpec is the typed JSON schema for a serialized microdrama episode.
// v2 fields are optional so pre-v2 episode.json manifests stay valid.
type EpisodeSpec struct {
	Series               string          `json:"series"`
	Episode              int             `json:"episode"`
	Brand                string          `json:"brand"`
	Language             string          `json:"language"`
	AspectRatio          string          `json:"aspect_ratio"`
	TargetDurationSec    float64         `json:"target_duration_sec"`
	FormatMode           string          `json:"format_mode,omitempty"`
	Hook03s              string          `json:"hook_0_3s"`
	SubtitleMode         string          `json:"subtitle_mode"`
	AIDisclosureRequired bool            `json:"ai_disclosure_required"`
	OmniRefImages        []string        `json:"omni_ref_images"`
	Cast                 []CastMember    `json:"cast"`
	Shots                []Shot          `json:"shots"`
	StrictV2             bool            `json:"strict_v2,omitempty"`
	Locations            []LocationAsset `json:"locations,omitempty"`
	Props                []PropAsset     `json:"props,omitempty"`
	DramaArc             *DramaArc       `json:"drama_arc,omitempty"`
	PresetCombo          string          `json:"preset_combo,omitempty"`
	LookPreset           string          `json:"look_preset,omitempty"`
	LightingPreset       string          `json:"lighting_preset,omitempty"`
}

// CastMember is one face-locked character in the 2+1 triangle bible.
type CastMember struct {
	ID                   string   `json:"id"`
	Name                 string   `json:"name"`
	Role                 string   `json:"role"`
	RefImage             string   `json:"ref_image"`
	WardrobeAnchor       string   `json:"wardrobe_anchor"`
	CharacterSheet3Panel bool     `json:"character_sheet_3panel,omitempty"`
	NeckCropFullBody     bool     `json:"neck_crop_full_body,omitempty"`
	VideoIDRef           string   `json:"video_id_ref,omitempty"`
	ColorSwatches        []string `json:"color_swatches,omitempty"`
	OutfitRef            string   `json:"outfit_ref,omitempty"`
	HairRef              string   `json:"hair_ref,omitempty"`
	SheetNotes           string   `json:"sheet_notes,omitempty"`
}

// Shot is one still anchor or Omni video clip.
type Shot struct {
	ID                 string   `json:"id"`
	Kind               string   `json:"kind"`
	DurationSec        float64  `json:"duration_sec"`
	Framing            string   `json:"framing"`
	Characters         []string `json:"characters"`
	Lens               string   `json:"lens"`
	Horizon            string   `json:"horizon"`
	Composition        string   `json:"composition"`
	KeyLight           string   `json:"key_light"`
	CameraAxis         string   `json:"camera_axis"`
	Easing             string   `json:"easing"`
	ShallowDOFOverride bool     `json:"shallow_dof_override"`
	Prompt             string   `json:"prompt"`
	LocationID         string   `json:"location_id,omitempty"`
	Props              []string `json:"props,omitempty"`
	ShotSize           string   `json:"shot_size,omitempty"` // EWS, WS, MS, MCU, CU, ECU
	Angle              string   `json:"angle,omitempty"`     // three-quarter, eye-level, low, high, ots, dutch
	EmotionalSubtext   string   `json:"emotional_subtext,omitempty"`
	MusicCue           string   `json:"music_cue,omitempty"` // e.g. "dead_stop", "swell", "ambient_only"
	CameraPreset       string   `json:"camera_preset,omitempty"`
	TransitionPreset   string   `json:"transition_preset,omitempty"`
}

// LocationAsset enforces the Higgsfield 4-check location lock ("~70% of video quality comes from location still").
type LocationAsset struct {
	ID                string `json:"id"`
	Name              string `json:"name"`
	RefImage          string `json:"ref_image"`
	Reverse180Ref     string `json:"reverse_180_ref"`
	MotivatedLight    string `json:"motivated_light"`
	AnchorObject      string `json:"anchor_object"`
	ThreeQuarterAngle bool   `json:"three_quarter_angle"`
}

// PropAsset enforces the >2-shot recurring prop lock and explicit owner role.
type PropAsset struct {
	ID              string `json:"id"`
	Name            string `json:"name"`
	RefImage        string `json:"ref_image"`
	Owner           string `json:"owner"`
	AppearanceCount int    `json:"appearance_count,omitempty"`
}

// DramaArc enforces the 4-part viral short-drama structure + K-drama music dead-stop climax.
type DramaArc struct {
	HookPeak          string `json:"hook_peak"`
	ContextTrope      string `json:"context_trope"`
	EscalationTwist   string `json:"escalation_twist"`
	Cliffhanger       string `json:"cliffhanger"`
	MusicDeadStopShot string `json:"music_dead_stop_shot"`
}

// Finding is one deterministic lint result.
type Finding struct {
	Code     string `json:"code"`
	ShotID   string `json:"shot_id,omitempty"`
	Severity string `json:"severity"`
	Message  string `json:"message"`
	Fix      string `json:"fix"`
}

// Report is the fail-closed lint output.
type Report struct {
	OK       bool      `json:"ok"`
	Series   string    `json:"series,omitempty"`
	Episode  int       `json:"episode,omitempty"`
	Brand    string    `json:"brand,omitempty"`
	Gates    []string  `json:"gates"`
	Findings []Finding `json:"findings"`
	Warnings []Finding `json:"warnings,omitempty"`
	Reminder string    `json:"instagram_ai_info_reminder,omitempty"`
}

// Load reads and unmarshals an episode JSON file.
func Load(path string) (EpisodeSpec, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return EpisodeSpec{}, err
	}
	return Parse(raw)
}

// Parse unmarshals episode JSON bytes.
func Parse(raw []byte) (EpisodeSpec, error) {
	var spec EpisodeSpec
	if err := json.Unmarshal(raw, &spec); err != nil {
		return EpisodeSpec{}, fmt.Errorf("episode json: %w", err)
	}
	return spec, nil
}

func (s EpisodeSpec) brandKey() string {
	return strings.ToLower(strings.TrimSpace(s.Brand))
}

// resolvedFormatMode returns the lint duration mode.
// Empty/omitted format_mode stays "serialized" so pre-upgrade manifests keep the 60-90s window.
func (s EpisodeSpec) resolvedFormatMode() string {
	mode := strings.ToLower(strings.TrimSpace(s.FormatMode))
	if mode == "" {
		return FormatModeSerialized
	}
	return mode
}

func shotLabel(sh Shot, idx int) string {
	if strings.TrimSpace(sh.ID) != "" {
		return sh.ID
	}
	return fmt.Sprintf("shot-%d", idx+1)
}
