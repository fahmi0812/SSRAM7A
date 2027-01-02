package menu

import (
	"fmt"
	"strings"
)

// Node is one entry in the /setup menu tree.
type Node struct {
	Code     string `json:"code"`
	Title    string `json:"title"`
	Skill    string `json:"skill,omitempty"`
	Children []Node `json:"children,omitempty"`
}

// SetupTree is the multi-function /setup catalog.
// Level 0 is always BUAT KONTEN then SIAPKAN & CEK.
// Existing Menu 1-6 and codes 1A-6C stay nested under BUAT KONTEN.
var SetupTree = []Node{
	{Code: "1", Title: "BUAT KONTEN", Children: []Node{
		{Code: "1", Title: "UGC & Iklan Produk", Skill: "ugc-review", Children: []Node{
			{Code: "1A", Title: "Review/Demo", Skill: "ugc-review"},
			{Code: "1B", Title: "Problem-Solusi", Skill: "ugc-review"},
			{Code: "1C", Title: "Storytelling/Founder + 360 product turntable", Skill: "ugc-review"},
			{Code: "1D", Title: "Battle A vs B", Skill: "ugc-review"},
			{Code: "1E", Title: "Wild/Eksperimental", Skill: "ugc-review"},
			{Code: "1F", Title: "Outfit showcase replicate", Skill: "portrait-pose-spec"},
			{Code: "1G", Title: "UGC hook variants", Skill: "clip-hook"},
			{Code: "1H", Title: "Talking digital human (fictional persona)", Skill: "ugc-review"},
		}},
		{Code: "2", Title: "Komik Bergerak & Bersuara", Skill: "komik-pilot", Children: []Node{
			{Code: "2A", Title: "Pilot Episode Baru 8-12 shot", Skill: "komik-pilot"},
			{Code: "2B", Title: "Lanjut Episode", Skill: "komik-pilot"},
			{Code: "2C", Title: "Action/Battle + mecha/vehicle props", Skill: "komik-pilot"},
			{Code: "2D", Title: "Slice-of-Life/Komedi/Emosional", Skill: "komik-pilot"},
			{Code: "2E", Title: "Trailer/Teaser", Skill: "komik-pilot"},
			{Code: "2F", Title: "Story-commerce comic panels from VO timeline", Skill: "komik-pilot"},
		}},
		{Code: "3", Title: "Kartun 2D / 2.5D Studio", Skill: "html-motion-studio", Children: []Node{
			{Code: "3A", Title: "Stickman Explainer FK-rig", Skill: "html-motion-studio"},
			{Code: "3B", Title: "Storytime/Sketsa 2D", Skill: "html-motion-studio"},
			{Code: "3C", Title: "Motion Infographic + ply2d/Visualize layer", Skill: "html-motion-studio"},
			{Code: "3D", Title: "2.5D Showcase addon + ply2d sprite-stack", Skill: "html-motion-studio"},
			{Code: "3E", Title: "Cinecode looks: claymation, paper collage, ink, pastel picture book", Skill: "html-motion-studio"},
			{Code: "3F", Title: "Named UI transitions for app demos", Skill: "html-motion-studio"},
			{Code: "3G", Title: "Series format reuse", Skill: "html-motion-studio"},
		}},
		{Code: "4", Title: "Remake Video Viral", Skill: "remake-formula", Children: []Node{
			{Code: "4A", Title: "Bedah Formula -> Remake + visual PR/diff explainer", Skill: "remake-formula"},
			{Code: "4B", Title: "Ganti Karakter/Niche", Skill: "remake-formula"},
			{Code: "4C", Title: "Upgrade Sinematik", Skill: "remake-formula"},
			{Code: "4D", Title: "Dari Top Tren", Skill: "remake-formula"},
			{Code: "4E", Title: "1:1 replicate: measure, first-frame lock, phase align, side-by-side", Skill: "remake-formula"},
			{Code: "4F", Title: "Template -> first frame -> segments -> original audio", Skill: "remake-formula"},
			{Code: "4G", Title: "Dance one-take: 2 refs + silent motion", Skill: "remake-formula"},
			{Code: "4H", Title: "Replication don't-try list", Skill: "remake-formula"},
		}},
		{Code: "5", Title: "Clipper & Potong Video Panjang", Skill: "clip-hook", Children: []Node{
			{Code: "5A", Title: "Auto-Cari 3-5 Momen Hook 9:16", Skill: "clip-hook"},
			{Code: "5B", Title: "Potong + Upgrade Audio 3-Layer & Subtitle", Skill: "clip-hook"},
			{Code: "5C", Title: "Highlight/Montage", Skill: "clip-hook"},
			{Code: "5D", Title: "Hook-type tagging (5 jenis hook)", Skill: "clip-hook"},
			{Code: "5E", Title: "Beat-cut", Skill: "clip-hook"},
		}},
		{Code: "6", Title: "Riset Tren & Sosmed", Skill: "trend-bedah", Children: []Node{
			{Code: "6A", Title: "Tarik Tren Hari Ini", Skill: "ssram-trend"},
			{Code: "6B", Title: "Bedah Video Viral F01-F12", Skill: "trend-bedah"},
			{Code: "6C", Title: "Ide & Jadwal Konten -> Menu 1-5 + interactive explainer", Skill: "ssram-trend"},
			{Code: "6D", Title: "Benchmark account dissection", Skill: "trend-bedah"},
			{Code: "6E", Title: "Last-30-days topic scan", Skill: "trend-bedah"},
			{Code: "6F", Title: "Prompt library lookup", Skill: "trend-bedah"},
		}},
		{Code: "MD", Title: "Microdrama series", Skill: "microdrama-studio", Children: []Node{
			{Code: "MD1", Title: "Character sheet lock", Skill: "microdrama-studio"},
			{Code: "MD2", Title: "Shorts story rules + A/B ending", Skill: "microdrama-studio"},
			{Code: "MD3", Title: "0-3s hook card", Skill: "clip-hook"},
		}},
		{Code: "SC", Title: "Story-commerce folk story", Skill: "trend-bedah", Children: []Node{
			{Code: "SC1", Title: "Benchmark dissection", Skill: "trend-bedah"},
			{Code: "SC2", Title: "Reversal ~every 30s", Skill: "trend-bedah"},
			{Code: "SC3", Title: "VO-timeline shot plan", Skill: "trend-bedah"},
			{Code: "SC4", Title: "Product-content fit, one SKU", Skill: "trend-bedah"},
			{Code: "SC5", Title: "Scale winning type to a series", Skill: "trend-bedah"},
		}},
		{Code: "IP", Title: "AI persona / virtual IP", Skill: "portrait-pose-spec", Children: []Node{
			{Code: "IP1", Title: "Character sheet", Skill: "portrait-pose-spec"},
			{Code: "IP2", Title: "Character card", Skill: "portrait-pose-spec"},
			{Code: "IP3", Title: "Asset library split / outfit swap", Skill: "portrait-pose-spec"},
			{Code: "IP4", Title: "Pose picker", Skill: "portrait-pose-spec"},
			{Code: "IP5", Title: "Anchor full-body image", Skill: "portrait-pose-spec"},
		}},
		{Code: "CF", Title: "Code-rendered film (no credits)", Skill: "html-motion-studio", Children: []Node{
			{Code: "CF1", Title: "Quick mode", Skill: "html-motion-studio"},
			{Code: "CF2", Title: "Film mode", Skill: "html-motion-studio"},
			{Code: "CF3", Title: "Style-frame approval", Skill: "html-motion-studio"},
			{Code: "CF4", Title: "Animatic approval", Skill: "html-motion-studio"},
			{Code: "CF5", Title: "Export 16:9 / 9:16 / 1:1", Skill: "html-motion-studio"},
		}},
		{Code: "LV", Title: "Long video 60-120s", Skill: "microdrama-studio", Children: []Node{
			{Code: "LV1", Title: "Character sheet lock", Skill: "microdrama-studio"},
			{Code: "LV2", Title: "~10s segments with stable tails", Skill: "microdrama-studio"},
			{Code: "LV3", Title: "4-5s tail-to-head transition clips", Skill: "microdrama-studio"},
			{Code: "LV4", Title: "One music track across segments", Skill: "microdrama-studio"},
			{Code: "LV5", Title: "Modular repair of failed segments", Skill: "ssram-check"},
		}},
		{Code: "DT", Title: "Dance one-take", Skill: "remake-formula", Children: []Node{
			{Code: "DT1", Title: "Full-body anchor + original portrait", Skill: "remake-formula"},
			{Code: "DT2", Title: "Silent motion reference", Skill: "remake-formula"},
			{Code: "DT3", Title: "3s test before full 15s", Skill: "remake-formula"},
			{Code: "DT4", Title: "Physics + handheld camera prompt", Skill: "remake-formula"},
		}},
	}},
	{Code: "2", Title: "SIAPKAN & CEK", Children: []Node{
		{Code: "P", Title: "Project", Skill: "ssram-start", Children: []Node{
			{Code: "P1", Title: "Archetype microdrama | virtual-ip | story-commerce", Skill: "ssram-start"},
			{Code: "P2", Title: "Target sosmed", Skill: "ssram-start"},
			{Code: "P3", Title: "Step 0 picture/text", Skill: "ssram-start"},
		}},
		{Code: "K", Title: "Persona & karakter", Skill: "portrait-pose-spec", Children: []Node{
			{Code: "K1", Title: "Character sheet", Skill: "portrait-pose-spec"},
			{Code: "K2", Title: "Character card", Skill: "portrait-pose-spec"},
			{Code: "K3", Title: "Asset library split / outfit swap", Skill: "portrait-pose-spec"},
			{Code: "K4", Title: "Pose picker", Skill: "portrait-pose-spec"},
			{Code: "K5", Title: "Anchor full-body image", Skill: "portrait-pose-spec"},
		}},
		{Code: "H", Title: "Hook lab", Skill: "clip-hook", Children: []Node{
			{Code: "H1", Title: "5 hook types + weak/strong rewrite", Skill: "clip-hook"},
			{Code: "H2", Title: "3-second stranger test", Skill: "clip-hook"},
			{Code: "H3", Title: "Hook from story", Skill: "clip-hook"},
			{Code: "H4", Title: "FB Pro + affiliate product-fit", Skill: "clip-hook"},
		}},
		{Code: "L", Title: "Look & camera", Skill: "ssram-make", Children: []Node{
			{Code: "L1", Title: "Preset list/show/suggest", Skill: "ssram-make"},
			{Code: "L2", Title: "CCD / DV recipes", Skill: "ssram-make"},
			{Code: "L3", Title: "Camera-move vocabulary", Skill: "ssram-make"},
		}},
		{Code: "A", Title: "Audio", Skill: "ssram-make", Children: []Node{
			{Code: "A1", Title: "Silent draft + caption timing", Skill: "html-motion-studio"},
			{Code: "A2", Title: "Beat grid", Skill: "ssram-make"},
			{Code: "A3", Title: "Licensed music log", Skill: "ssram-ship"},
			{Code: "A4", Title: "Loudnorm", Skill: "ssram-make"},
		}},
		{Code: "Q", Title: "QA", Skill: "ssram-check", Children: []Node{
			{Code: "Q1", Title: "Frame-sample QA, redo failed segments only", Skill: "ssram-check"},
			{Code: "Q2", Title: "Scored reference review loop", Skill: "ssram-check"},
			{Code: "Q3", Title: "Replication acceptance: face/outfit/phase/music", Skill: "remake-formula"},
		}},
		{Code: "F", Title: "Finishing & delivery", Skill: "ssram-ship", Children: []Node{
			{Code: "F1", Title: "2K upscale", Skill: "ssram-ship"},
			{Code: "F2", Title: "60 fps interpolation option", Skill: "ssram-ship"},
			{Code: "F3", Title: "Thumbnail + caption matched to content", Skill: "ssram-ship"},
			{Code: "F4", Title: "Multi-aspect export", Skill: "ssram-ship"},
			{Code: "F5", Title: "AI label reminder", Skill: "ssram-ship"},
		}},
		{Code: "N", Title: "Sessions", Skill: "ssram-start", Children: []Node{
			{Code: "N1", Title: "Studio/Scout spawn-or-reuse status", Skill: "ssram-start"},
		}},
	}},
}

// RenderSetupTree prints level 0 first, then the deeper tree.
func RenderSetupTree() string {
	var b strings.Builder
	b.WriteString("Menu /setup\n")
	for _, top := range SetupTree {
		b.WriteString(fmt.Sprintf("%s. %s\n", top.Code, top.Title))
	}
	b.WriteString("Kode 1A-6C tetap berlaku. Pilih 1 atau 2, lalu kode di bawah.\n")
	for _, top := range SetupTree {
		b.WriteString("\n")
		b.WriteString(fmt.Sprintf("%s. %s\n", top.Code, top.Title))
		writeNodes(&b, top.Children, "  ")
	}
	return b.String()
}

func writeNodes(b *strings.Builder, nodes []Node, indent string) {
	for _, n := range nodes {
		if n.Skill != "" {
			b.WriteString(fmt.Sprintf("%s%s  %s  [%s]\n", indent, n.Code, n.Title, n.Skill))
		} else {
			b.WriteString(fmt.Sprintf("%s%s  %s\n", indent, n.Code, n.Title))
		}
		if len(n.Children) > 0 {
			writeNodes(b, n.Children, indent+"  ")
		}
	}
}

// TreeLookup finds a node by code. Level-0 "1"/"2" match BUAT KONTEN / SIAPKAN & CEK
// only when the code is exactly those group ids; nested catalog numbers stay reachable
// as "1" under group 1 via path, but Lookup for production still uses 1A-6C.
func TreeLookup(code string) (Node, bool) {
	want := strings.ToUpper(strings.TrimSpace(code))
	if want == "" {
		return Node{}, false
	}
	var found Node
	var walk func([]Node) bool
	walk = func(nodes []Node) bool {
		for _, n := range nodes {
			if strings.ToUpper(n.Code) == want && n.Code != "1" && n.Code != "2" {
				found = n
				return true
			}
			if walk(n.Children) {
				return true
			}
		}
		return false
	}
	if walk(SetupTree) {
		return found, true
	}
	for _, top := range SetupTree {
		if top.Code == want {
			return top, true
		}
	}
	return Node{}, false
}

// TreeLeaves returns every leaf skill mapping.
func TreeLeaves() []Node {
	var out []Node
	var walk func([]Node)
	walk = func(nodes []Node) {
		for _, n := range nodes {
			if len(n.Children) == 0 {
				out = append(out, n)
				continue
			}
			walk(n.Children)
		}
	}
	walk(SetupTree)
	return out
}
