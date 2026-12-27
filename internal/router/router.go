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
	ID          string   `json:"id"`
	Pack        string   `json:"pack"`
	Title       string   `json:"title"`
	Description string   `json:"description"`
	Path        string   `json:"path"`
	Tags        []string `json:"tags"`
	Aliases     []string `json:"aliases"`
}

// Catalog is the on-disk skill registry.
type Catalog struct {
	Version  int                            `json:"version"`
	Skills   []Skill                        `json:"skills"`
	Synonyms map[string]map[string][]string `json:"synonyms"`
}

// Hit is a ranked router result.
type Hit struct {
	Skill Skill
	Score float64
}

// LoadCatalog reads registry/catalog.json.
func LoadCatalog(path string) (*Catalog, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var c Catalog
	if err := json.Unmarshal(raw, &c); err != nil {
		return nil, err
	}
	return &c, nil
}

// DefaultCatalogPath resolves registry/catalog.json from root.
func DefaultCatalogPath(root string) string {
	return filepath.Join(root, "registry", "catalog.json")
}

var stopwords = map[string]struct{}{
	"dan": {}, "yang": {}, "untuk": {}, "di": {}, "ke": {}, "dari": {}, "dengan": {},
	"the": {}, "and": {}, "for": {}, "with": {}, "to": {}, "in": {}, "of": {}, "a": {}, "an": {},
	"buat": {}, "bikin": {}, "please": {}, "tolong": {},
}

// Tokenize splits bilingual text into lowercase terms.
func Tokenize(s string) []string {
	s = strings.ToLower(s)
	var b strings.Builder
	for _, r := range s {
		if unicode.IsLetter(r) || unicode.IsDigit(r) || r == '/' || r == '-' {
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

func (c *Catalog) expand(tokens []string) []string {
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
	}
	if c == nil {
		return out
	}
	for _, langMap := range c.Synonyms {
		for canon, syns := range langMap {
			canonToks := Tokenize(canon)
			all := append([]string{}, canonToks...)
			for _, s := range syns {
				all = append(all, Tokenize(s)...)
			}
			hit := false
			for _, t := range tokens {
				for _, a := range all {
					if t == a {
						hit = true
						break
					}
				}
				if hit {
					break
				}
			}
			if hit {
				for _, a := range all {
					add(a)
				}
			}
		}
	}
	return out
}

func skillDoc(s Skill) []string {
	parts := []string{s.ID, s.Pack, s.Title, s.Description, strings.Join(s.Tags, " "), strings.Join(s.Aliases, " ")}
	return Tokenize(strings.Join(parts, " "))
}

// Route ranks skills with BM25 after bilingual synonym expansion.
func (c *Catalog) Route(query, pack string, top int) []Hit {
	if top <= 0 {
		top = 5
	}
	q := c.expand(Tokenize(query))
	if len(q) == 0 {
		return nil
	}
	type doc struct {
		skill Skill
		tf    map[string]int
		len   int
	}
	var docs []doc
	df := map[string]int{}
	var totalLen int
	for _, sk := range c.Skills {
		if pack != "" && pack != "full" && sk.Pack != pack {
			continue
		}
		toks := skillDoc(sk)
		tf := map[string]int{}
		for _, t := range toks {
			tf[t]++
		}
		docs = append(docs, doc{skill: sk, tf: tf, len: len(toks)})
		totalLen += len(toks)
		seen := map[string]struct{}{}
		for t := range tf {
			if _, ok := seen[t]; ok {
				continue
			}
			seen[t] = struct{}{}
			df[t]++
		}
	}
	if len(docs) == 0 {
		return nil
	}
	avgdl := float64(totalLen) / float64(len(docs))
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

// RouteCommand maps free-text Indonesian/English onto a unified verb.
func RouteCommand(query string) (verb, mode string) {
	q := strings.ToLower(strings.TrimSpace(query))
	q = strings.TrimPrefix(q, "/")
	switch {
	case hasAny(q, "mulai", "start", "setup", "onboard"):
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
