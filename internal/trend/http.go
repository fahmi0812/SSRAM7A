package trend

import (
	"encoding/json"
	"io"
	"net/http"
	"strconv"
	"strings"
	"time"
)

const dashboardHTML = `<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>SSRAM7A Trend</title>
  <style>
    body { font-family: ui-sans-serif, system-ui, sans-serif; margin: 2rem; background: #0f1115; color: #e8eaed; }
    h1 { font-size: 1.4rem; }
    a { color: #8ab4f8; }
    code { background: #1b1f27; padding: 0.1rem 0.35rem; border-radius: 4px; }
    .card { background: #171a21; border: 1px solid #2a3140; border-radius: 10px; padding: 1rem; margin: 0.8rem 0; }
  </style>
</head>
<body>
  <h1>SSRAM7A /riset</h1>
  <p>Lightweight Go TrendRadar API. Heavy ML stays in <code>workers/bedah-ml/</code>.</p>
  <div class="card">
    <div><a href="/api/health">/api/health</a></div>
    <div><a href="/api/trends">/api/trends</a></div>
    <div><a href="/api/formulas">/api/formulas</a></div>
    <div><a href="/api/handoffs">/api/handoffs</a></div>
  </div>
  <div class="card">
    <p>CLI: <code>ssram trend today</code> · <code>ssram trend bedah "..."</code> · <code>ssram trend ide --handoff</code></p>
    <p>Handoff: <code>ssram make ugc --from-trend &lt;id&gt;</code></p>
  </div>
</body>
</html>`

// Handler serves the JSON API and embedded dashboard.
func (e *Engine) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_, _ = io.WriteString(w, dashboardHTML)
	})
	mux.HandleFunc("/api/health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{
			"ok":       true,
			"engine":   "ssram-trend",
			"runtime":  "go-net-http",
			"formulas": len(e.Library.Formulas),
			"findings": len(e.Library.Findings),
		})
	})
	mux.HandleFunc("/api/formulas", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, http.StatusOK, e.Library)
	})
	mux.HandleFunc("/api/trends", func(w http.ResponseWriter, r *http.Request) {
		niche := r.URL.Query().Get("niche")
		limit, _ := strconv.Atoi(r.URL.Query().Get("limit"))
		q := r.URL.Query().Get("q")
		var items []Item
		var err error
		if q != "" {
			_, _, _ = e.Today(niche, 20)
			items, err = e.Store.SearchItems(q, limit)
		} else {
			items, _, err = e.Today(niche, limit)
		}
		if err != nil {
			writeJSON(w, http.StatusInternalServerError, map[string]any{"ok": false, "error": err.Error()})
			return
		}
		fresh := BoardFreshness(items, time.Now())
		writeJSON(w, http.StatusOK, map[string]any{
			"ok": true, "items": items,
			"observed_on": fresh.ObservedOn, "age_days": fresh.AgeDays,
			"stale": fresh.Stale, "stale_after_days": fresh.StaleAfterDays,
		})
	})
	mux.HandleFunc("/api/bedah", func(w http.ResponseWriter, r *http.Request) {
		input := r.URL.Query().Get("input")
		deep := r.URL.Query().Get("deep_ml") == "1"
		if r.Method == http.MethodPost {
			var body struct {
				Input  string `json:"input"`
				DeepML bool   `json:"deep_ml"`
			}
			_ = json.NewDecoder(r.Body).Decode(&body)
			if body.Input != "" {
				input = body.Input
			}
			deep = deep || body.DeepML
		}
		if strings.TrimSpace(input) == "" {
			writeJSON(w, http.StatusBadRequest, map[string]any{"ok": false, "error": "input required"})
			return
		}
		res, err := e.Bedah(input, deep)
		if err != nil {
			writeJSON(w, http.StatusInternalServerError, map[string]any{"ok": false, "error": err.Error()})
			return
		}
		writeJSON(w, http.StatusOK, res)
	})
	mux.HandleFunc("/api/ide", func(w http.ResponseWriter, r *http.Request) {
		niche := r.URL.Query().Get("niche")
		formula := r.URL.Query().Get("formula")
		mode := r.URL.Query().Get("mode")
		handoff := r.URL.Query().Get("handoff") == "1" || r.URL.Query().Get("handoff") == "true"
		if r.Method == http.MethodPost {
			var body struct {
				Niche   string `json:"niche"`
				Formula string `json:"formula"`
				Mode    string `json:"mode"`
				Handoff bool   `json:"handoff"`
			}
			_ = json.NewDecoder(r.Body).Decode(&body)
			if body.Niche != "" {
				niche = body.Niche
			}
			if body.Formula != "" {
				formula = body.Formula
			}
			if body.Mode != "" {
				mode = body.Mode
			}
			handoff = handoff || body.Handoff
		}
		ideas, hands, err := e.Ide(niche, formula, mode, handoff)
		if err != nil {
			writeJSON(w, http.StatusInternalServerError, map[string]any{"ok": false, "error": err.Error()})
			return
		}
		board, _, _ := e.Today(niche, 5)
		fresh := BoardFreshness(board, time.Now())
		writeJSON(w, http.StatusOK, map[string]any{
			"ok": true, "ideas": ideas, "handoffs": hands,
			"observed_on": fresh.ObservedOn, "age_days": fresh.AgeDays,
			"stale": fresh.Stale, "stale_after_days": fresh.StaleAfterDays,
		})
	})
	mux.HandleFunc("/api/handoffs", func(w http.ResponseWriter, r *http.Request) {
		id := r.URL.Query().Get("id")
		if id != "" {
			h, err := e.Store.GetHandoff(id)
			if err != nil {
				writeJSON(w, http.StatusNotFound, map[string]any{"ok": false, "error": err.Error()})
				return
			}
			writeJSON(w, http.StatusOK, h)
			return
		}
		list, err := e.Store.ListHandoffs(50)
		if err != nil {
			writeJSON(w, http.StatusInternalServerError, map[string]any{"ok": false, "error": err.Error()})
			return
		}
		writeJSON(w, http.StatusOK, map[string]any{"ok": true, "handoffs": list})
	})
	return mux
}

// Serve listens on addr with the trend handler.
func (e *Engine) Serve(addr string) error {
	if addr == "" {
		addr = ":8787"
	}
	return http.ListenAndServe(addr, e.Handler())
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	_ = enc.Encode(v)
}
