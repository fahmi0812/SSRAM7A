package trend

// Item is one cached or live trend row.
type Item struct {
	ID         string  `json:"id"`
	Source     string  `json:"source"`
	Niche      string  `json:"niche"`
	Title      string  `json:"title"`
	Topic      string  `json:"topic"`
	Country    string  `json:"country"`
	Platform   string  `json:"platform"`
	Rank       int     `json:"rank"`
	Score      float64 `json:"score"`
	URL        string  `json:"url"`
	ObservedOn string  `json:"observed_on"`
}

// SeedItems is the offline fallback board used when live fetch is unavailable.
func SeedItems() []Item {
	return []Item{
		{ID: "seed-tech-1", Source: "seed", Niche: "tech", Title: "Rahasia edit video viral dalam 3 detik", Topic: "edit video viral", Country: "ID", Platform: "tiktok", Rank: 1, Score: 98, ObservedOn: "2026-12-27"},
		{ID: "seed-tech-2", Source: "seed", Niche: "tech", Title: "AI agent lokal tanpa cloud", Topic: "ai agent", Country: "ID", Platform: "youtube", Rank: 2, Score: 91, ObservedOn: "2026-12-27"},
		{ID: "seed-tech-3", Source: "seed", Niche: "tech", Title: "HP 2 jutaan kamera setara flagship", Topic: "gadget", Country: "ID", Platform: "tiktok", Rank: 3, Score: 87, ObservedOn: "2026-12-27"},
		{ID: "seed-food-1", Source: "seed", Niche: "food", Title: "Kopi susu gula aren 15 detik", Topic: "kopi susu", Country: "ID", Platform: "tiktok", Rank: 1, Score: 94, ObservedOn: "2026-12-27"},
		{ID: "seed-food-2", Source: "seed", Niche: "food", Title: "99% orang salah masak nasi goreng", Topic: "hack masak", Country: "ID", Platform: "youtube", Rank: 2, Score: 88, ObservedOn: "2026-12-27"},
		{ID: "seed-komik-1", Source: "seed", Niche: "komik", Title: "Plot twist manhwa 8 panel", Topic: "komik twist", Country: "ID", Platform: "tiktok", Rank: 1, Score: 90, ObservedOn: "2026-12-27"},
		{ID: "seed-ugc-1", Source: "seed", Niche: "ugc", Title: "Review jujur skincare 7 hari", Topic: "ugc review", Country: "ID", Platform: "instagram", Rank: 1, Score: 86, ObservedOn: "2026-12-27"},
		{ID: "seed-ugc-2", Source: "seed", Niche: "ugc", Title: "A vs B earbuds battle", Topic: "battle produk", Country: "ID", Platform: "tiktok", Rank: 2, Score: 84, ObservedOn: "2026-12-27"},
		{ID: "seed-clip-1", Source: "seed", Niche: "clip", Title: "Podcast hook 3 detik pertama", Topic: "clip hook", Country: "ID", Platform: "youtube", Rank: 1, Score: 83, ObservedOn: "2026-12-27"},
		{ID: "seed-global-1", Source: "seed", Niche: "global", Title: "Douyin year-end recap format", Topic: "year recap", Country: "CN", Platform: "douyin", Rank: 1, Score: 80, ObservedOn: "2026-12-27"},
		{ID: "seed-global-2", Source: "seed", Niche: "global", Title: "JP classy zoom-in product demo", Topic: "zoom hook", Country: "JP", Platform: "youtube", Rank: 2, Score: 79, ObservedOn: "2026-12-27"},
		{ID: "seed-animal-1", Source: "seed", Niche: "animal", Title: "Kucing kaget cucumber expectation vs reality", Topic: "animal loop", Country: "US", Platform: "tiktok", Rank: 1, Score: 92, ObservedOn: "2026-12-27"},
	}
}
