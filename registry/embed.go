package registryfs

import _ "embed"

// PresetsJSON is the compiled-in 5-layer preset library so ssram works from any cwd.
//
//go:embed presets.json
var PresetsJSON []byte

// PresetsSchemaJSON is the compiled-in JSON Schema for presets.json.
//
//go:embed presets.schema.json
var PresetsSchemaJSON []byte
