package trend

import (
	"testing"
	"time"
)

func TestBoardFreshnessStaleAndFreshFixtures(t *testing.T) {
	now := time.Date(2026, 12, 31, 15, 0, 0, 0, time.UTC)

	stale := BoardFreshness([]Item{
		{ObservedOn: "2026-12-24"},
		{ObservedOn: "2026-12-25"},
	}, now)
	if stale.ObservedOn != "2026-12-25" || stale.AgeDays != 6 || !stale.Stale || stale.StaleAfterDays != 1 {
		t.Fatalf("stale fixture: %+v", stale)
	}

	fresh := BoardFreshness([]Item{
		{ObservedOn: "2026-12-30"},
		{ObservedOn: "2026-12-31"},
	}, now)
	if fresh.ObservedOn != "2026-12-31" || fresh.AgeDays != 0 || fresh.Stale {
		t.Fatalf("fresh fixture: %+v", fresh)
	}

	yesterday := BoardFreshness([]Item{{ObservedOn: "2026-12-30"}}, now)
	if yesterday.Stale || yesterday.AgeDays != 1 {
		t.Fatalf("yesterday should stay inside the 1-day threshold: %+v", yesterday)
	}
}
