package menu

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// WritePreviewCards renders lightweight SVG cards into cacheDir.
// Cards stay on local disk under $DATA_DIR/cache/previews and never enter git assets/.
func WritePreviewCards(cacheDir string) ([]string, error) {
	if err := os.MkdirAll(cacheDir, 0o755); err != nil {
		return nil, err
	}
	var written []string
	write := func(name, title, subtitle, color string) error {
		path := filepath.Join(cacheDir, name)
		svg := cardSVG(title, subtitle, color)
		if err := os.WriteFile(path, []byte(svg), 0o644); err != nil {
			return err
		}
		written = append(written, path)
		return nil
	}
	if err := write("step0-picture.svg", "Setup with Picture", "Kartu visual lokal", "#2563eb"); err != nil {
		return nil, err
	}
	if err := write("step0-text.svg", "Setup no Picture", "Teks cepat", "#0f766e"); err != nil {
		return nil, err
	}
	colors := []string{"#b45309", "#7c3aed", "#be123c", "#0369a1", "#3f6212", "#9f1239"}
	for _, top := range Catalog {
		if err := write(fmt.Sprintf("menu-%d.svg", top.Number), fmt.Sprintf("%d. %s", top.Number, top.Title), "Menu utama", colors[top.Number-1]); err != nil {
			return nil, err
		}
		for _, sub := range top.Subs {
			if err := write(sub.Code+".svg", sub.Code+"  "+sub.Title, top.Title, colors[top.Number-1]); err != nil {
				return nil, err
			}
		}
	}
	return written, nil
}

func cardSVG(title, subtitle, color string) string {
	title = escapeXML(title)
	subtitle = escapeXML(subtitle)
	return fmt.Sprintf(`<svg xmlns="http://www.w3.org/2000/svg" width="480" height="160" viewBox="0 0 480 160">
  <rect width="480" height="160" rx="16" fill="%s"/>
  <text x="24" y="70" fill="#ffffff" font-size="22" font-family="sans-serif">%s</text>
  <text x="24" y="108" fill="#f8fafc" font-size="16" font-family="sans-serif">%s</text>
</svg>
`, color, title, subtitle)
}

func escapeXML(s string) string {
	r := strings.NewReplacer("&", "&amp;", "<", "&lt;", ">", "&gt;", `"`, "&quot;")
	return r.Replace(s)
}
