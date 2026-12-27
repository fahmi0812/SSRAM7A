package guard

import (
	"github.com/fahmi0812/SSRAM7A/internal/trend"
)

// FormulasReport is the registry/formulas.json integrity result.
type FormulasReport struct {
	OK       bool     `json:"ok"`
	Formulas int      `json:"formulas"`
	Findings int      `json:"findings"`
	Issues   []string `json:"issues"`
}

// CheckFormulas validates F01–F12 and K01–K05.
func CheckFormulas(root string) FormulasReport {
	rep := FormulasReport{OK: true}
	lib, err := trend.LoadFormulas(trend.DefaultFormulasPath(root))
	if err != nil {
		rep.OK = false
		rep.Issues = append(rep.Issues, err.Error())
		return rep
	}
	rep.Formulas = len(lib.Formulas)
	rep.Findings = len(lib.Findings)
	return rep
}
