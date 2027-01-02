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

// BibleVirtualIP is the compiled-in Virtual IP persona BIBLE starter.
//
//go:embed BIBLE.virtual-ip.template.md
var BibleVirtualIP string

// StateVirtualIP is the compiled-in Virtual IP persona STATE starter.
//
//go:embed STATE.virtual-ip.template.json
var StateVirtualIP string

// BibleStoryCommerce is the compiled-in audio-first story-commerce BIBLE starter.
//
//go:embed BIBLE.story-commerce.template.md
var BibleStoryCommerce string

// StateStoryCommerce is the compiled-in audio-first story-commerce STATE starter.
//
//go:embed STATE.story-commerce.template.json
var StateStoryCommerce string
