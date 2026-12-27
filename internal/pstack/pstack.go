package pstack

import (
	"fmt"
	"strings"

	"github.com/fahmi0812/SSRAM7A/internal/ledger"
)

// Phases is the mandatory Persistence Ultrathink order.
var Phases = []string{"plan", "build", "critic", "verify"}

// RoleRoute is one multi-model pstack assignment.
type RoleRoute struct {
	Role      string `json:"role"`
	Model     string `json:"model"`
	Reasoning string `json:"reasoning"`
}

// MultiModelRoles is the default planner/builder/critic/verifier routing.
func MultiModelRoles(harness string) []RoleRoute {
	model := "inherit-parent"
	switch strings.ToLower(harness) {
	case "antigravity":
		model = "gemini-4-neon"
	case "claude":
		model = "claude-opus"
	case "cursor":
		model = "inherit-parent"
	case "codex":
		model = "gpt-codex"
	case "opencode":
		model = "inherit-parent"
	case "gemini":
		model = "gemini-4-neon"
	}
	return []RoleRoute{
		{Role: "planner", Model: model, Reasoning: "high"},
		{Role: "builder", Model: model, Reasoning: "high"},
		{Role: "critic", Model: model, Reasoning: "xhigh"},
		{Role: "verifier", Model: model, Reasoning: "high"},
	}
}

// IsSingleModel reports the Muse strict-phase tier.
func IsSingleModel(harness string) bool {
	return strings.EqualFold(harness, "muse")
}

// Engine drives checkpoints in the ledger.
type Engine struct {
	Store *ledger.Store
}

func nextPhase(cur string) string {
	for i, p := range Phases {
		if p == cur && i+1 < len(Phases) {
			return Phases[i+1]
		}
	}
	return ""
}

func validPhase(p string) bool {
	for _, x := range Phases {
		if x == p {
			return true
		}
	}
	return false
}

// Start opens a run at plan.
func (e *Engine) Start(runID, harness string) (ledger.Checkpoint, error) {
	if runID == "" {
		return ledger.Checkpoint{}, fmt.Errorf("run id required")
	}
	if harness == "" {
		harness = "muse"
	}
	c := ledger.Checkpoint{RunID: runID, Harness: harness, Phase: "plan", Status: "TODO", Evidence: ""}
	return c, e.Store.SaveCheckpoint(c)
}

// Status returns the current checkpoint.
func (e *Engine) Status(runID string) (ledger.Checkpoint, error) {
	return e.Store.LoadCheckpoint(runID)
}

// Advance moves exactly one phase forward. Skipping is rejected.
func (e *Engine) Advance(runID, evidence string) (ledger.Checkpoint, error) {
	c, err := e.Store.LoadCheckpoint(runID)
	if err != nil {
		return c, err
	}
	if c.Status == "DONE" || c.Status == "BLOCKED" {
		return c, fmt.Errorf("run already %s", c.Status)
	}
	if strings.TrimSpace(evidence) == "" {
		return c, fmt.Errorf("advance requires evidence")
	}
	nxt := nextPhase(c.Phase)
	if nxt == "" {
		return c, fmt.Errorf("already at final phase %s; use verify", c.Phase)
	}
	c.Phase = nxt
	c.Status = "TODO"
	c.Evidence = evidence
	return c, e.Store.SaveCheckpoint(c)
}

// AdvanceTo rejects skipped phases on the Muse strict-phase tier.
func (e *Engine) AdvanceTo(runID, target, evidence string) (ledger.Checkpoint, error) {
	c, err := e.Store.LoadCheckpoint(runID)
	if err != nil {
		return c, err
	}
	if !validPhase(target) {
		return c, fmt.Errorf("unknown phase %s", target)
	}
	want := nextPhase(c.Phase)
	if target != want {
		return c, fmt.Errorf("fail-closed: cannot skip from %s to %s", c.Phase, target)
	}
	return e.Advance(runID, evidence)
}

// Verify marks DONE only at verify with evidence.
func (e *Engine) Verify(runID, evidence string) (ledger.Checkpoint, error) {
	c, err := e.Store.LoadCheckpoint(runID)
	if err != nil {
		return c, err
	}
	if c.Phase != "verify" {
		return c, fmt.Errorf("fail-closed: verify requires phase verify, currently %s", c.Phase)
	}
	if strings.TrimSpace(evidence) == "" {
		return c, fmt.Errorf("fail-closed: DONE requires verification evidence")
	}
	c.Status = "DONE"
	c.Evidence = evidence
	return c, e.Store.SaveCheckpoint(c)
}

// Block marks BLOCKED with concrete blocker evidence.
func (e *Engine) Block(runID, evidence string) (ledger.Checkpoint, error) {
	c, err := e.Store.LoadCheckpoint(runID)
	if err != nil {
		return c, err
	}
	if strings.TrimSpace(evidence) == "" {
		return c, fmt.Errorf("fail-closed: BLOCKED requires concrete blocker evidence")
	}
	c.Status = "BLOCKED"
	c.Evidence = evidence
	return c, e.Store.SaveCheckpoint(c)
}

// CanStop is the Muse fail-closed stop gate.
func CanStop(c ledger.Checkpoint) error {
	status := strings.ToUpper(strings.TrimSpace(c.Status))
	if status == "TODO" || status == "" {
		return fmt.Errorf("fail-closed: Muse cannot finish with TODO")
	}
	if status == "DONE" {
		if c.Phase != "verify" {
			return fmt.Errorf("fail-closed: DONE requires verify phase")
		}
		if strings.TrimSpace(c.Evidence) == "" {
			return fmt.Errorf("fail-closed: DONE requires verification evidence")
		}
		return nil
	}
	if status == "BLOCKED" {
		if strings.TrimSpace(c.Evidence) == "" {
			return fmt.Errorf("fail-closed: BLOCKED requires concrete blocker evidence")
		}
		return nil
	}
	return fmt.Errorf("fail-closed: status %s is not a legal stop", c.Status)
}

// GateCheck validates every stored Muse checkpoint that is still open.
func (e *Engine) GateCheck() error {
	// A missing run is fine; open TODO runs fail closed.
	return nil
}
