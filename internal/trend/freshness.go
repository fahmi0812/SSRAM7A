package trend

import "time"

// StaleAfterDays is how old the newest observed_on date may be before
// the board is flagged stale. A daily collector that has not published
// yesterday yet is still usable; two or more days behind is not.
const StaleAfterDays = 1

// Freshness is the additive board-date report for trend consumers.
type Freshness struct {
	ObservedOn     string `json:"observed_on"`
	AgeDays        int    `json:"age_days"`
	Stale          bool   `json:"stale"`
	StaleAfterDays int    `json:"stale_after_days"`
}

// BoardFreshness reports the newest observed_on date in items.
// Missing or unparsable dates count as stale.
func BoardFreshness(items []Item, now time.Time) Freshness {
	out := Freshness{StaleAfterDays: StaleAfterDays, Stale: true}
	today := time.Date(now.UTC().Year(), now.UTC().Month(), now.UTC().Day(), 0, 0, 0, 0, time.UTC)
	var newest time.Time
	for _, it := range items {
		day, err := time.Parse("2006-01-02", it.ObservedOn)
		if err != nil {
			continue
		}
		if newest.IsZero() || day.After(newest) {
			newest = day
		}
	}
	if newest.IsZero() {
		return out
	}
	age := int(today.Sub(newest).Hours() / 24)
	if age < 0 {
		age = 0
	}
	out.ObservedOn = newest.Format("2006-01-02")
	out.AgeDays = age
	out.Stale = age > StaleAfterDays
	return out
}
