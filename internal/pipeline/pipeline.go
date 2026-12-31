package pipeline

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"
	"unicode"

	"github.com/fahmi0812/SSRAM7A/internal/trend"
)

const (
	TrendSchema    = "ssram.pipeline.trend.v1"
	PackageSchema  = "ssram.pipeline.package.v1"
	ApprovedSchema = "ssram.pipeline.package.v1"
	PostedSchema   = "ssram.pipeline.posted.v1"
	DefaultDir     = "/workspace/ai-influencer"
	DefaultChar    = "fahmi-ai-character"
	DefaultAILine  = "Pengungkapan AI (QA-14): Konten ini dibuat dengan AI. AI disclosure (QA-14): This content is AI-generated."
	DefaultAILabel = "Checklist label AI: Aktifkan label AI di platform sebelum unggah. AI label checklist: Toggle the platform AI label before upload."
)

var (
	dateFolder    = regexp.MustCompile(`^\d{4}-\d{2}-\d{2}$`)
	safeID        = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`)
	aiLineNeedles = []string{
		"Pengungkapan AI (QA-14)",
		"AI disclosure (QA-14)",
		"Pengungkapan Media Sintetis (QA-14)",
		"Synthetic Media Disclosure (QA-14)",
	}
	labelNeedles = []string{
		"Checklist label AI:",
		"AI label checklist:",
	}
)

// Dir resolves the opt-in pipeline root.
// Unset flag and unset SSRAM_PIPELINE_DIR leave the pipeline off.
func Dir(flagOn bool) string {
	env := strings.TrimSpace(os.Getenv("SSRAM_PIPELINE_DIR"))
	if env != "" {
		return env
	}
	if flagOn {
		return DefaultDir
	}
	return ""
}

// Enabled reports whether trend/render should write pipeline files.
func Enabled(flagOn bool) bool {
	return Dir(flagOn) != ""
}

// EnsureLayout creates the five pipeline folders. approved/ and posted/ stay empty.
func EnsureLayout(root string) error {
	if root == "" {
		return fmt.Errorf("pipeline dir required")
	}
	for _, sub := range []string{"trends", "persona", "queue", "approved", "posted"} {
		if err := os.MkdirAll(filepath.Join(root, sub), 0o755); err != nil {
			return err
		}
	}
	return nil
}

// AtomicWrite writes data to path via a same-directory temp file and rename.
func AtomicWrite(path string, data []byte, perm os.FileMode) error {
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(filepath.Dir(path), ".tmp-pipeline-*")
	if err != nil {
		return err
	}
	tmpName := tmp.Name()
	defer func() { _ = os.Remove(tmpName) }()
	if _, err := tmp.Write(data); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Chmod(perm); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Sync(); err != nil {
		_ = tmp.Close()
		return err
	}
	if err := tmp.Close(); err != nil {
		return err
	}
	return os.Rename(tmpName, path)
}

// AtomicCopy copies src onto dst atomically.
func AtomicCopy(src, dst string) error {
	raw, err := os.ReadFile(src)
	if err != nil {
		return err
	}
	return AtomicWrite(dst, raw, 0o644)
}

// TrendPick is one trends/YYYY-MM-DD/<pick_id>.json file.
type TrendPick struct {
	Schema     string  `json:"schema"`
	ID         string  `json:"id"`
	PickedAt   string  `json:"picked_at"`
	Platform   string  `json:"platform"`
	Title      string  `json:"title"`
	WhyNow     string  `json:"why_now"`
	Hook03s    string  `json:"hook_0_3s"`
	SourceURL  string  `json:"source_url"`
	ObservedOn string  `json:"observed_on"`
	Score      float64 `json:"score"`
	HandoffID  string  `json:"handoff_id,omitempty"`
	Status     string  `json:"status"`
}

// Package is queue/<pick_id>/package.json. approved/ reuses this shape with status approved.
type Package struct {
	Schema           string   `json:"schema"`
	ID               string   `json:"id"`
	TrendID          string   `json:"trend_id"`
	Character        string   `json:"character"`
	Platforms        []string `json:"platforms"`
	Caption          string   `json:"caption"`
	MP4              string   `json:"mp4"`
	SHA256           string   `json:"sha256"`
	ReceiptID        string   `json:"receipt_id"`
	VideoQAOK        bool     `json:"video_qa_ok"`
	AntiRewindOK     bool     `json:"anti_rewind_ok"`
	Status           string   `json:"status"`
	AIDisclosure     string   `json:"ai_disclosure,omitempty"`
	AIDisclosureLine string   `json:"ai_disclosure_line,omitempty"`
	AILabelChecklist string   `json:"ai_label_checklist,omitempty"`
	AILabelRequired  bool     `json:"ai_label_required,omitempty"`
}

// PostedReceipt is the documented posted/ shape. This package does not write it.
type PostedReceipt struct {
	Schema    string `json:"schema"`
	PackageID string `json:"package_id"`
	Platform  string `json:"platform"`
	PostedAt  string `json:"posted_at"`
	PostURL   string `json:"post_url"`
	SHA256    string `json:"sha256"`
}

// WriteTrendPicks writes one pick file per item. Reruns overwrite the same paths.
func WriteTrendPicks(root string, items []trend.Item, now time.Time) ([]string, error) {
	if err := EnsureLayout(root); err != nil {
		return nil, err
	}
	if now.IsZero() {
		now = time.Now().UTC()
	}
	var written []string
	for i, it := range items {
		pick := pickFromItem(it, i+1, now)
		day := pickDay(it.ObservedOn, now)
		path := filepath.Join(root, "trends", day, pick.ID+".json")
		if prev, err := readTrendPick(path); err == nil && prev.ID == pick.ID && prev.PickedAt != "" {
			pick.PickedAt = prev.PickedAt
		}
		raw, err := json.MarshalIndent(pick, "", "  ")
		if err != nil {
			return written, err
		}
		raw = append(raw, '\n')
		if err := AtomicWrite(path, raw, 0o644); err != nil {
			return written, err
		}
		written = append(written, path)
	}
	return written, nil
}

func pickFromItem(it trend.Item, rank int, now time.Time) TrendPick {
	id := SanitizeID(it.ID)
	if id == "" {
		plat := SanitizeID(it.Platform)
		if plat == "" {
			plat = "unknown"
		}
		id = fmt.Sprintf("tr_%s_%s_%02d", now.UTC().Format("20060102"), plat, rank)
	}
	why := strings.TrimSpace(it.Topic)
	if why == "" {
		why = strings.TrimSpace(it.Title)
	}
	if it.ObservedOn != "" {
		why = strings.TrimSpace(why + " · observed_on " + it.ObservedOn)
	}
	return TrendPick{
		Schema:     TrendSchema,
		ID:         id,
		PickedAt:   now.UTC().Format(time.RFC3339),
		Platform:   it.Platform,
		Title:      it.Title,
		WhyNow:     why,
		Hook03s:    it.Title,
		SourceURL:  it.URL,
		ObservedOn: it.ObservedOn,
		Score:      it.Score,
		Status:     "picked",
	}
}

func pickDay(observed string, now time.Time) string {
	if dateFolder.MatchString(observed) {
		return observed
	}
	return now.UTC().Format("2006-01-02")
}

func readTrendPick(path string) (TrendPick, error) {
	var pick TrendPick
	raw, err := os.ReadFile(path)
	if err != nil {
		return pick, err
	}
	err = json.Unmarshal(raw, &pick)
	return pick, err
}

// SanitizeID keeps pick ids filesystem-safe.
func SanitizeID(id string) string {
	id = strings.TrimSpace(id)
	if id == "" || strings.Contains(id, "..") {
		return ""
	}
	var b strings.Builder
	for _, r := range id {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '.' || r == '_' || r == '-' {
			b.WriteRune(r)
		} else {
			b.WriteByte('-')
		}
	}
	out := strings.Trim(b.String(), "-.")
	if !safeID.MatchString(out) {
		return ""
	}
	return out
}

// RenderWork is the persona/<pick_id>/ write after ssram render.
type RenderWork struct {
	PickID       string
	Character    string
	Mode         string
	Project      string
	OutputMP4    string
	Caption      string
	Payload      map[string]any
	PublishPacks []string
}

// WriteRender copies work files into persona/<pick_id>/ and queues only when QA gates pass.
// A failed gate removes any previous queue/<pick_id>/ so a rerun cannot leave a stale package.
func WriteRender(root string, work RenderWork) (map[string]any, error) {
	pick := SanitizeID(work.PickID)
	if pick == "" {
		return nil, fmt.Errorf("pipeline render requires --pick <pick_id>")
	}
	if err := EnsureLayout(root); err != nil {
		return nil, err
	}
	persona := filepath.Join(root, "persona", pick)
	if err := os.MkdirAll(filepath.Join(persona, "project"), 0o755); err != nil {
		return nil, err
	}
	character := strings.TrimSpace(work.Character)
	if character == "" {
		character = DefaultChar
	}
	brief := map[string]any{
		"pick_id":   pick,
		"mode":      work.Mode,
		"project":   work.Project,
		"character": character,
		"caption":   work.Caption,
	}
	if err := writeJSON(filepath.Join(persona, "brief.json"), brief); err != nil {
		return nil, err
	}
	if work.Project != "" {
		_ = copyIfExists(filepath.Join(work.Project, "storyboard.json"), filepath.Join(persona, "project", "storyboard.json"))
		_ = copyIfExists(filepath.Join(work.Project, "publish_pack.md"), filepath.Join(persona, "publish_pack.md"))
	}

	videoOK := asBool(work.Payload["video_qa_ok"])
	antiOK := asBool(work.Payload["anti_rewind_ok"])
	ok := asBool(work.Payload["ok"]) && videoOK && antiOK
	out := work.OutputMP4
	if out == "" {
		if p, _ := work.Payload["output_path"].(string); p != "" {
			out = p
		}
	}
	if out != "" {
		if _, err := os.Stat(out); err == nil {
			if err := AtomicCopy(out, filepath.Join(persona, "render.mp4")); err != nil {
				return nil, err
			}
		}
	}

	receiptID := receiptIDFrom(work.Payload)
	sha, _ := work.Payload["sha256"].(string)
	if rec, isMap := work.Payload["receipt"].(map[string]any); isMap {
		if receiptID == "" {
			receiptID, _ = rec["receipt_id"].(string)
		}
		if sha == "" {
			sha, _ = rec["sha256"].(string)
		}
	}
	receipt := map[string]any{
		"receipt_id":     receiptID,
		"sha256":         sha,
		"video_qa_ok":    videoOK,
		"anti_rewind_ok": antiOK,
		"ok":             ok,
		"output_path":    out,
	}
	if err := writeJSON(filepath.Join(persona, "receipt.json"), receipt); err != nil {
		return nil, err
	}

	result := map[string]any{
		"pipeline_dir": root,
		"pick_id":      pick,
		"persona_dir":  persona,
		"queued":       false,
	}
	queueDir := filepath.Join(root, "queue", pick)
	if !ok || receiptID == "" || sha == "" {
		_ = os.RemoveAll(queueDir)
		result["queue_blocked"] = true
		return result, nil
	}

	if err := os.MkdirAll(queueDir, 0o755); err != nil {
		return nil, err
	}
	if err := AtomicCopy(filepath.Join(persona, "render.mp4"), filepath.Join(queueDir, "render.mp4")); err != nil {
		_ = os.RemoveAll(queueDir)
		return nil, err
	}
	caption := strings.TrimSpace(work.Caption)
	if caption == "" {
		caption = pick
	}
	pkg := Package{
		Schema:       PackageSchema,
		ID:           "pk_" + pick,
		TrendID:      pick,
		Character:    character,
		Platforms:    []string{"x", "instagram", "facebook", "tiktok"},
		Caption:      caption,
		MP4:          "render.mp4",
		SHA256:       sha,
		ReceiptID:    receiptID,
		VideoQAOK:    true,
		AntiRewindOK: true,
		Status:       "queued",
	}
	applyPublishPack(&pkg, work.PublishPacks, work.Project, persona)
	ensureAILabels(&pkg)
	if err := writeJSON(filepath.Join(queueDir, "package.json"), pkg); err != nil {
		_ = os.RemoveAll(queueDir)
		return nil, err
	}
	result["queued"] = true
	result["queue_dir"] = queueDir
	result["package"] = pkg
	return result, nil
}

func applyPublishPack(pkg *Package, extra []string, project, persona string) {
	candidates := append([]string{}, extra...)
	if project != "" {
		candidates = append(candidates, filepath.Join(project, "publish_pack.md"))
	}
	if persona != "" {
		candidates = append(candidates, filepath.Join(persona, "publish_pack.md"))
	}
	for _, path := range candidates {
		raw, err := os.ReadFile(path)
		if err != nil {
			continue
		}
		text := string(raw)
		if line := firstLineContaining(text, aiLineNeedles); line != "" {
			pkg.AIDisclosureLine = line
			pkg.AILabelRequired = true
		}
		if line := firstLineContaining(text, labelNeedles); line != "" {
			pkg.AILabelChecklist = line
			pkg.AILabelRequired = true
		}
		if tier := disclosureTier(text); tier != "" {
			pkg.AIDisclosure = tier
		}
		if pkg.AIDisclosureLine != "" || pkg.AILabelChecklist != "" {
			return
		}
	}
}

func ensureAILabels(pkg *Package) {
	if strings.TrimSpace(pkg.AIDisclosureLine) == "" {
		pkg.AIDisclosureLine = DefaultAILine
	}
	if strings.TrimSpace(pkg.AILabelChecklist) == "" {
		pkg.AILabelChecklist = DefaultAILabel
	}
	if strings.TrimSpace(pkg.AIDisclosure) == "" {
		pkg.AIDisclosure = "stylized_exempt"
	}
	pkg.AILabelRequired = true
}

func firstLineContaining(text string, needles []string) string {
	for _, line := range strings.Split(text, "\n") {
		trim := strings.TrimSpace(strings.TrimPrefix(strings.TrimSpace(line), "- "))
		for _, n := range needles {
			if strings.Contains(trim, n) {
				return trim
			}
		}
	}
	return ""
}

func disclosureTier(text string) string {
	for _, line := range strings.Split(text, "\n") {
		if strings.Contains(line, "ai_disclosure") {
			if strings.Contains(line, "realistic_synthetic") {
				return "realistic_synthetic"
			}
			if strings.Contains(line, "stylized_exempt") {
				return "stylized_exempt"
			}
		}
	}
	return ""
}

func receiptIDFrom(payload map[string]any) string {
	if payload == nil {
		return ""
	}
	if id, _ := payload["receipt_id"].(string); id != "" {
		return id
	}
	switch rec := payload["receipt"].(type) {
	case map[string]any:
		id, _ := rec["receipt_id"].(string)
		return id
	default:
		raw, err := json.Marshal(payload["receipt"])
		if err != nil {
			return ""
		}
		var m map[string]any
		if json.Unmarshal(raw, &m) != nil {
			return ""
		}
		id, _ := m["receipt_id"].(string)
		return id
	}
}

func writeJSON(path string, v any) error {
	raw, err := json.MarshalIndent(v, "", "  ")
	if err != nil {
		return err
	}
	return AtomicWrite(path, append(raw, '\n'), 0o644)
}

func copyIfExists(src, dst string) error {
	if _, err := os.Stat(src); err != nil {
		return err
	}
	return AtomicCopy(src, dst)
}

func asBool(v any) bool {
	switch t := v.(type) {
	case bool:
		return t
	case string:
		return strings.EqualFold(t, "true") || t == "1"
	default:
		return false
	}
}
