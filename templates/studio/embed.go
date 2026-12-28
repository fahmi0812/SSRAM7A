package studiotemplates

import _ "embed"

// Bible is the compiled-in studio BIBLE starter so ssram setup works from any cwd.
//
//go:embed BIBLE.template.md
var Bible string

// State is the compiled-in studio STATE starter so ssram setup works from any cwd.
//
//go:embed STATE.template.json
var State string
