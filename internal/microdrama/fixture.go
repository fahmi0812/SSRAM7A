package microdrama

// ValidEpisode1 is the passing @studiozxz Episode 1 fixture (The Plus-One Clause).
func ValidEpisode1() EpisodeSpec {
	optics := "shot on 35mm film, 50mm prime lens, f/1.8 shallow depth of field, eye-level camera, single-point perspective, level horizon, golden ratio off-center composition with foreground midground background, warm chandelier key light from upper-left casting soft shadows to lower-right, matching single specular catchlight in both eyes"
	still := func(id, framing string, chars []string, extra string) Shot {
		return Shot{
			ID: id, Kind: KindStill, DurationSec: 0, Framing: framing, Characters: chars,
			Lens: "50mm f/1.8", Horizon: "eye-level, level horizon",
			Composition: "golden ratio, rule of thirds, off-center",
			KeyLight:    "warm chandelier key light from upper-left, soft shadows, matching catchlight in both eyes",
			Prompt:      optics + ". " + extra,
		}
	}
	omni := func(id, framing string, chars []string, axis, extra string) Shot {
		return Shot{
			ID: id, Kind: KindOmniVideo, DurationSec: 8, Framing: framing, Characters: chars,
			Lens: "50mm f/1.8", Horizon: "eye-level, level horizon",
			Composition: "golden ratio, rule of thirds, off-center",
			KeyLight:    "warm chandelier key light from upper-left, soft shadows, matching catchlight in both eyes",
			CameraAxis:  axis,
			Easing:      "camera begins still, eases smoothly into the move, and settles gently to a stop",
			Prompt:      optics + ". " + axis + ". camera begins still, eases smoothly, settles gently. " + extra,
		}
	}
	return EpisodeSpec{
		Series:               "The Plus-One Clause",
		Episode:              1,
		Brand:                BrandStudioZXZ,
		Language:             LanguageEnglish,
		AspectRatio:          AspectVertical,
		TargetDurationSec:    75,
		Hook03s:              "She arrived as the plus-one. The clause said she could not stay.",
		SubtitleMode:         SubtitleCleanEN,
		AIDisclosureRequired: true,
		OmniRefImages: []string{
			"refs/elara-face.png",
			"refs/vivienne-face.png",
			"refs/julian-face.png",
			"refs/ballroom-bokeh.png",
		},
		Cast: []CastMember{
			{ID: "elara", Name: "Elara", Role: "lead", RefImage: "refs/elara-face.png", WardrobeAnchor: "black silk column gown, gold ear cuff"},
			{ID: "vivienne", Name: "Vivienne", Role: "rival", RefImage: "refs/vivienne-face.png", WardrobeAnchor: "ivory satin slip, diamond tennis bracelet"},
			{ID: "julian", Name: "Julian", Role: "foil", RefImage: "refs/julian-face.png", WardrobeAnchor: "midnight tuxedo, loosened black tie"},
		},
		Shots: []Shot{
			still("s01", FramingEstablishing, []string{"elara"}, "Elara pauses at the ballroom threshold, distant curtains in bokeh, architecture kept to one side of frame."),
			omni("s02", FramingSoloCloseup, []string{"elara"}, "locked tripod static shot", "Elara hears the clause and does not blink."),
			omni("s03", FramingSoloMedium, []string{"vivienne"}, "slow smooth dolly-in along a straight axis", "Vivienne lifts a champagne flute, smile too precise."),
			omni("s04", FramingSoloCloseup, []string{"julian"}, "subtle handheld micro-breathe", "Julian looks past the cameras, jaw tight."),
			omni("s05", FramingSoloCloseup, []string{"elara"}, "locked tripod static shot", "Elara answers in one quiet sentence."),
			omni("s06", FramingSoloMedium, []string{"vivienne"}, "gentle pan", "Vivienne turns toward the terrace doors, still alone in frame."),
			omni("s07", FramingTwoShot, []string{"elara", "julian"}, "locked tripod static shot", "Elara and Julian share a two-shot; no third face enters."),
			omni("s08", FramingSoloCloseup, []string{"elara"}, "slow smooth dolly-in along a straight axis", "Hold on Elara as the room noise drops."),
			still("s09", FramingSoloMedium, []string{"julian"}, "Julian in medium, wardrobe anchor locked, ballroom bokeh behind."),
			omni("s10", FramingSoloCloseup, []string{"vivienne"}, "locked tripod static shot", "Vivienne's bracelet catches the same upper-left key."),
		},
	}
}

// SlopEpisode is a poisoned AI-slop fixture that must fail closed.
func SlopEpisode() EpisodeSpec {
	spec := ValidEpisode1()
	spec.TargetDurationSec = 180
	spec.AIDisclosureRequired = false
	spec.Hook03s = ""
	spec.OmniRefImages = []string{"a", "b", "c", "d", "e", "f", "g"}
	spec.Shots[1].Prompt = "wide-angle dynamic 360 orbit around 3 characters standing in front of a balcony iron railing and stone staircase with dramatic lighting from all sides, centered mugshot, constant speed linear pan"
	spec.Shots[1].Lens = "24mm wide-angle"
	spec.Shots[1].Horizon = "horizon split"
	spec.Shots[1].Composition = "centered mugshot"
	spec.Shots[1].KeyLight = "dramatic lighting from all sides"
	spec.Shots[1].CameraAxis = "360 orbit"
	spec.Shots[1].Easing = "constant speed"
	spec.Shots[1].Characters = []string{"elara", "vivienne", "julian"}
	spec.Shots[1].Framing = FramingTwoShot
	spec.Shots[2].Prompt = "subject bisected by a stone staircase, 16mm fisheye, dead center"
	spec.Shots[2].ShallowDOFOverride = false
	return spec
}

// CloneShot returns a shallow copy of ValidEpisode1 with shot i replaced by fn.
func MutateShot(spec EpisodeSpec, idx int, fn func(*Shot)) EpisodeSpec {
	out := spec
	out.Shots = append([]Shot{}, spec.Shots...)
	out.Cast = append([]CastMember{}, spec.Cast...)
	out.OmniRefImages = append([]string{}, spec.OmniRefImages...)
	if idx >= 0 && idx < len(out.Shots) {
		sh := out.Shots[idx]
		fn(&sh)
		out.Shots[idx] = sh
	}
	return out
}
