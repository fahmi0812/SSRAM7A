package router

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"unicode"
)

// Skill is one catalog entry.
type Skill struct {
	ID           string   `json:"id"`
	Pack         string   `json:"pack"`
	Title        string   `json:"title"`
	Description  string   `json:"description"`
	Path         string   `json:"path"`
	Tags         []string `json:"tags"`
	Aliases      []string `json:"aliases"`
	Harnesses    []string `json:"harnesses,omitempty"`
	MuseEligible bool     `json:"muse_eligible,omitempty"`
	SourcePlugin string   `json:"source_plugin,omitempty"`
	Bytes        int      `json:"bytes,omitempty"`
}

// Catalog is the on-disk skill registry.
type Catalog struct {
	Version  int                            `json:"version"`
	Skills   []Skill                        `json:"skills"`
	Synonyms map[string]map[string][]string `json:"synonyms"`
	index    *bm25Index
}

// Hit is a ranked router result.
type Hit struct {
	Skill Skill   `json:"skill"`
	Score float64 `json:"score"`
}

type indexedDoc struct {
	skill Skill
	tf    map[string]int
	len   int
}

type bm25Index struct {
	docs     []indexedDoc
	df       map[string]int
	avgdl    float64
	synonyms map[string][]string
}

// LoadCatalog reads registry/catalog.json and builds the BM25 index.
func LoadCatalog(path string) (*Catalog, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var c Catalog
	if err := json.Unmarshal(raw, &c); err != nil {
		return nil, err
	}
	c.build()
	return &c, nil
}

// DefaultCatalogPath resolves registry/catalog.json from root.
func DefaultCatalogPath(root string) string {
	return filepath.Join(root, "registry", "catalog.json")
}

var stopwords = map[string]struct{}{
	"dan": {}, "yang": {}, "untuk": {}, "di": {}, "ke": {}, "dari": {}, "dengan": {},
	"the": {}, "and": {}, "for": {}, "with": {}, "to": {}, "in": {}, "of": {}, "a": {}, "an": {},
	"buat": {}, "bikin": {}, "please": {}, "tolong": {}, "baru": {},
}

// Tokenize splits bilingual text into lowercase terms.
func Tokenize(s string) []string {
	s = strings.ToLower(s)
	var b strings.Builder
	for _, r := range s {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '/' || r == '-' || r == '.' {
			b.WriteRune(r)
		} else {
			b.WriteByte(' ')
		}
	}
	var out []string
	for _, tok := range strings.Fields(b.String()) {
		if _, skip := stopwords[tok]; skip {
			continue
		}
		if len(tok) < 2 && tok != "x" {
			continue
		}
		out = append(out, tok)
	}
	return out
}

func skillDoc(s Skill) []string {
	parts := []string{
		s.ID, s.Pack, s.Title, s.Description, s.SourcePlugin,
		strings.Join(s.Tags, " "), strings.Join(s.Aliases, " "), strings.Join(s.Harnesses, " "),
	}
	return Tokenize(strings.Join(parts, " "))
}

func (c *Catalog) build() {
	idx := &bm25Index{
		df:       map[string]int{},
		synonyms: map[string][]string{},
	}
	var totalLen int
	for _, sk := range c.Skills {
		toks := skillDoc(sk)
		tf := map[string]int{}
		for _, t := range toks {
			tf[t]++
		}
		idx.docs = append(idx.docs, indexedDoc{skill: sk, tf: tf, len: len(toks)})
		totalLen += len(toks)
		for t := range tf {
			idx.df[t]++
		}
	}
	if len(idx.docs) > 0 {
		idx.avgdl = float64(totalLen) / float64(len(idx.docs))
	}
	for _, langMap := range c.Synonyms {
		for canon, syns := range langMap {
			all := append([]string{}, Tokenize(canon)...)
			for _, s := range syns {
				all = append(all, Tokenize(s)...)
			}
			for _, key := range all {
				idx.synonyms[key] = uniqueAppend(idx.synonyms[key], all...)
			}
		}
	}
	c.index = idx
}

func uniqueAppend(dst []string, extra ...string) []string {
	seen := map[string]struct{}{}
	for _, t := range dst {
		seen[t] = struct{}{}
	}
	for _, t := range extra {
		if t == "" {
			continue
		}
		if _, ok := seen[t]; ok {
			continue
		}
		seen[t] = struct{}{}
		dst = append(dst, t)
	}
	return dst
}

func (c *Catalog) expand(tokens []string) []string {
	if c.index == nil {
		c.build()
	}
	seen := map[string]struct{}{}
	var out []string
	add := func(t string) {
		if t == "" {
			return
		}
		if _, ok := seen[t]; ok {
			return
		}
		seen[t] = struct{}{}
		out = append(out, t)
	}
	for _, t := range tokens {
		add(t)
		for _, syn := range c.index.synonyms[t] {
			add(syn)
		}
	}
	return out
}

func skillAllowed(s Skill, pack, harness string) bool {
	if pack != "" && pack != "full" && s.Pack != pack {
		return false
	}
	if harness == "" {
		return true
	}
	h := strings.ToLower(harness)
	if h == "muse" && !s.MuseEligible && len(s.Harnesses) > 0 {
		return false
	}
	if h == "grokbot" || h == "upcomputer" {
		return true
	}
	if len(s.Harnesses) == 0 {
		return true
	}
	for _, x := range s.Harnesses {
		if strings.EqualFold(x, h) {
			return true
		}
	}
	return false
}

// Route ranks skills with BM25 after bilingual synonym expansion.
func (c *Catalog) Route(query, pack string, top int) []Hit {
	return c.RouteFiltered(query, pack, "", top)
}

// RouteFiltered ranks skills with optional pack and harness filters.
func (c *Catalog) RouteFiltered(query, pack, harness string, top int) []Hit {
	if top <= 0 {
		top = 5
	}
	if c.index == nil {
		c.build()
	}
	q := c.expand(Tokenize(query))
	if len(q) == 0 {
		return nil
	}
	var docs []indexedDoc
	df := map[string]int{}
	var totalLen int
	for _, d := range c.index.docs {
		if !skillAllowed(d.skill, pack, harness) {
			continue
		}
		docs = append(docs, d)
		totalLen += d.len
		for t := range d.tf {
			df[t]++
		}
	}
	if len(docs) == 0 {
		return nil
	}
	avgdl := float64(totalLen) / float64(len(docs))
	if avgdl == 0 {
		avgdl = 1
	}
	k1 := 1.2
	b := 0.75
	N := float64(len(docs))
	var hits []Hit
	for _, d := range docs {
		var score float64
		for _, term := range q {
			f := float64(d.tf[term])
			if f == 0 {
				continue
			}
			n := float64(df[term])
			idf := math.Log(1 + (N-n+0.5)/(n+0.5))
			denom := f + k1*(1-b+b*float64(d.len)/avgdl)
			score += idf * (f * (k1 + 1) / denom)
		}
		// Exact id/title token boost keeps short queries stable.
		idToks := Tokenize(d.skill.ID + " " + d.skill.Title)
		qToks := Tokenize(query)
		for _, term := range qToks {
			for _, idt := range idToks {
				if term == idt {
					score += 1.5
				}
			}
		}
		score += domainBoost(qToks, d.skill)
		if score > 0 {
			hits = append(hits, Hit{Skill: d.skill, Score: score})
		}
	}
	sort.Slice(hits, func(i, j int) bool {
		if hits[i].Score == hits[j].Score {
			return hits[i].Skill.ID < hits[j].Skill.ID
		}
		return hits[i].Score > hits[j].Score
	})
	if len(hits) > top {
		hits = hits[:top]
	}
	return hits
}

func domainBoost(qToks []string, s Skill) float64 {
	q := map[string]struct{}{}
	for _, t := range qToks {
		q[t] = struct{}{}
	}
	has := func(words ...string) bool {
		for _, w := range words {
			if _, ok := q[w]; ok {
				return true
			}
		}
		return false
	}
	id := strings.ToLower(s.ID + " " + s.Title + " " + strings.Join(s.Tags, " "))
	var boost float64
	if has("blender", "rigging", "shader", "animasi", "animation") && (strings.Contains(id, "blender") || strings.Contains(id, "rig") || s.Pack == "3d") {
		boost += 8
		if strings.Contains(id, "blender") {
			boost += 6
		}
	}
	if has("komik", "comic", "manhwa", "episode") && strings.Contains(id, "komik") {
		boost += 6
	}
	if has("godot", "gdscript") && strings.Contains(id, "godot") {
		boost += 6
	}
	return boost
}

// RouteCommand maps free-text Indonesian/English onto a unified verb.
func RouteCommand(query string) (verb, mode string) {
	q := strings.ToLower(strings.TrimSpace(query))
	q = strings.TrimPrefix(q, "/")
	switch {
	case q == "setup" || strings.HasPrefix(q, "setup "):
		return "setup", ""
	case hasAny(q, "mulai", "start", "onboard"):
		return "start", ""
	case hasAny(q, "cek", "check", "doctor", "verify"):
		return "check", ""
	case hasAny(q, "kirim", "ship", "export", "backup", "deliver"):
		return "ship", ""
	case hasAny(q, "update", "perbarui", "upgrade binary"):
		return "update", ""
	case hasAny(q, "riset", "tren", "trend", "bedah formula", "jadwal konten"):
		return "trend", trendMode(q)
	case hasAny(q, "kartun", "cartoon", "stickman", "2.5d", "2d studio"):
		return "make", "kartun"
	case hasAny(q, "komik", "manhwa", "manga", "webtoon", "comic"):
		return "make", "komik"
	case hasAny(q, "remake", "viral remake", "buat ulang"):
		return "make", "remake"
	case hasAny(q, "clip", "clipper", "potong", "podcast"):
		return "make", "clip"
	case hasAny(q, "sosmed", "social", "instagram", "tiktok caption"):
		return "make", "sosmed"
	case hasAny(q, "ugc", "iklan", "produk", "review", "affiliate"):
		return "make", "ugc"
	case hasAny(q, "buat", "make", "bikin"):
		return "make", ""
	}
	return "", ""
}

func trendMode(q string) string {
	switch {
	case hasAny(q, "bedah"):
		return "bedah"
	case hasAny(q, "ide", "jadwal"):
		return "ide"
	default:
		return "tren"
	}
}

func hasAny(q string, words ...string) bool {
	for _, w := range words {
		if strings.Contains(q, w) {
			return true
		}
	}
	return false
}
