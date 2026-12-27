package brain

// Built-in creative pools adapted from mankidev/antialgorithm (MIT),
// plus lived-in Indonesian / local settings so seeds stay specific.

var methodFamilies = map[string][]string{
	"hand and print": {
		"woodcut", "screen print", "rubber stamp", "spray stencil", "cut paper collage",
		"photocopy zine", "gouache", "ink brush", "ballpoint sketch", "marker on cardboard",
		"embroidery", "hand painted shop sign", "children's crayon drawing", "spray paint graffiti",
		"chalk on pavement",
	},
	"screen and machine": {
		"LED dot matrix", "old CRT screen", "thermal receipt printer", "brutalist web page",
		"early 3D video game", "phone screenshot", "spreadsheet chart", "vector icon set",
		"glitched video frame", "airport departure board", "arcade cabinet art", "e-ink display",
		"low poly render", "CAD wireframe", "pixel font on a car dashboard",
	},
	"camera and science": {
		"flash film photo", "long exposure photo", "infrared photo", "x-ray image",
		"thermal camera image", "satellite image", "microscope image", "security camera still",
		"night vision footage", "macro photo", "drone photo from straight above", "sonar scan",
		"weather radar map", "motion blur photo", "underwater photo",
	},
	"material and light": {
		"neon tubes", "stained glass", "mosaic tiles", "glazed ceramic", "glossy 3D render",
		"chrome and glass render", "holographic foil", "clay model photo", "inflatable plastic",
		"folded paper", "string and pins", "carved wood relief", "light painting",
		"shadow puppets", "frosted acrylic with backlight",
	},
}

var visualPools = map[string][]string{
	"color": {
		"one ink only", "black and white with one accent", "two colors that clash",
		"colors taken from the subject's material", "full color with one hue in charge",
		"very pale and high key", "very dark and low key", "fluorescent", "only earth colors",
		"metallic", "colors of a place at a set hour", "gray with one warm spot",
		"cold colors only", "warm colors only", "the colors of a machine screen", "colors of food",
	},
	"layout": {
		"subject huge and cropped by the edges", "subject tiny in a large empty field",
		"seen from straight above", "seen from far below", "one detail very close",
		"one thing repeated many times", "split into two halves", "the text is the image",
		"strong diagonal", "low and off center", "deep layers from front to back",
		"a crowd of small parts", "a single line across the frame", "framed by something in front",
		"upside down or turned", "one big shape and nothing else",
	},
	"type": {
		"hand lettered", "cut out letters", "stencil letters", "tall condensed", "very wide",
		"old style serif", "typewriter", "flowing script", "stacked words", "type on a curve",
		"only small type", "one giant word", "letters built from the subject", "mixed found letters",
		"no type at all if allowed", "type set vertically",
	},
}

var textPools = map[string][]string{
	"voice": {
		"a witness in first person", "instructions in second person", "a plain list",
		"a short letter", "overheard dialogue", "one long sentence", "short fragments",
		"question and answer", "a note left for someone", "a review by someone tired",
		"a child explaining it", "someone who disagrees", "a voice from the future looking back",
		"a rumor passed on",
	},
	"entry": {
		"a sound", "a smell", "a single object", "a mistake", "a rule", "a place",
		"the ending", "a body feeling", "a thing that is missing", "a complaint", "a habit",
		"a misunderstanding", "a gesture", "a question nobody answers",
	},
	"register": {
		"plain", "formal", "dry", "warm", "blunt", "playful", "terse", "careful", "nervous", "proud",
	},
}

var ideaPools = map[string][]string{
	"verb": {
		"trade", "hide", "build", "repair", "sort", "follow", "trap", "grow", "deliver", "swap",
		"borrow", "steal", "listen", "stack", "balance", "burn", "wash", "guess", "herd", "queue",
		"bargain", "cook", "dig", "signal", "wait", "measure", "lose", "rescue", "copy", "share",
	},
	"constraint": {
		"only one try", "it gets worse when you wait", "you cannot see it directly",
		"someone else controls half of it", "all of it is borrowed and must go back",
		"it only works in one place", "two rules that fight", "the tool wears out with use",
		"the crowd decides", "you are too small for it", "nobody speaks the same language",
		"the reward is also the cost", "it must be done in silence", "it happens to many at once",
	},
	"scale": {
		"one person", "a family", "a street", "a whole town", "a crowd of strangers",
		"a machine", "an animal", "a single room", "two rivals", "a team that does not get along",
	},
	"pressure": {
		"a deadline", "a rival", "a debt", "weather", "a rule that changes", "noise", "hunger",
		"a promise", "a rumor", "running out of space", "a guest who will not leave", "fatigue",
	},
}

var builtinAnchors = []string{
	"ladder", "bicycle", "glove", "mirror", "bread", "magnet", "compass", "hinge", "fog", "bee",
	"copper", "thread", "lamp", "drum", "sponge", "scissors", "ice", "cactus", "radio", "bridge",
	"key", "feather", "brick", "orange", "train", "coin", "bone", "cloud", "button", "mushroom",
	"wire", "fan", "tooth", "bell", "window", "kite", "ash", "honey", "nail", "moth", "paint",
	"tent", "elevator", "umbrella", "cassette", "dice", "spoon", "candle", "lock", "stairs",
	"battery", "garden hose", "skateboard", "laundry", "traffic cone", "ticket", "alarm clock",
	"snail", "cable", "balloon", "ring", "knot", "crane", "pump", "mask", "barcode", "tire",
	"zip", "comb", "fork", "parachute", "chair", "puddle", "smoke", "chili", "rice", "sand",
	"escalator", "satellite dish", "lemon", "goat", "camel", "bamboo", "lantern", "scooter",
	"vending machine", "pigeon", "ceiling fan", "water tank", "mango", "plastic chair", "antenna",
	"glass bottle", "sunflower", "cardboard box", "headphones", "rug", "tea glass", "bus",
	"rice cooker with a taped lid", "Indomie carton under the kasir desk", "ojek helmet on a plastic chair",
	"warung glass of teh botol", "kartu e-money with a cracked corner", "galon of refill water",
	"kabel roll by the kos door", "payung lipat that never closes", "magic com rice crust",
}

var builtinSettings = []string{
	"a rooftop", "a parking lot after closing", "a highway service station", "a night bus",
	"a housing block courtyard", "a shopping mall basement", "the industrial edge of town",
	"a stadium after the match", "a train station", "a border crossing", "a student dorm",
	"a market in the rain", "a neighborhood still being built", "an airport at night",
	"a car wash", "a laundromat", "a wedding", "a server room", "a hospital corridor",
	"a school gym", "a gas station far from town", "a food court", "a construction crane cab",
	"a bus depot", "a hotel kitchen", "a police station waiting room", "a hair salon",
	"a local radio station", "a cemetery on a holiday", "a car repair shop", "a back yard",
	"a supermarket at closing time", "an apartment stairwell", "a power plant", "a funeral",
	"a playground at dusk", "a public pool", "a post office", "a phone repair stall",
	"the open land outside town", "the highest place nearby", "the water nearest the town",
	"warung kopi after maghrib", "halte TransJakarta at pulang kerja", "pasar tradisional before 7am",
	"gang perumahan after rain", "warteg next to the stasiun", "angkot ngetem under a flyover",
	"pos ronda with a thermos", "kos-kosan lantai dua", "bengkel motor with a hanging radio",
	"lapangan futsal komplek", "toko kelontong with a glass counter", "dapur rumah kontrakan",
	"parkiran minimarket at midnight", "mushola kantor during istirahat", "fotokopi stall near campus",
}

var builtinRegions = []string{
	"Georgia (the country)", "northern Chile", "Kerala", "Hokkaido", "the Scottish Highlands",
	"Anatolia", "Sicily", "Ghana", "Mongolia", "Quebec", "Java", "the Faroe Islands", "Oaxaca",
	"Morocco", "Finnish Lapland", "the Philippines", "Patagonia", "Kenya", "Vietnam", "Iceland",
	"Bavaria", "Poland", "Sri Lanka", "the Andes of Peru", "Portugal", "Nigeria", "Korea",
	"Brazil's northeast", "Ukraine", "Ethiopia", "Wales", "Nepal", "Senegal", "Sardinia",
	"Kazakhstan", "the Basque Country", "Tasmania", "Cuba", "Bangladesh", "the American Midwest",
	"Iran", "Croatia", "Colombia", "Taiwan", "Egypt", "Norway", "Bolivia", "Uzbekistan",
	"Yogyakarta", "Makassar", "Bandung", "Medan", "Surabaya kampung", "Bali village inland",
	"Pontianak", "Manado", "Solo", "Padang",
}

var noAnchor = []string{
	"no single object, build it from a pattern of the place",
	"no single object, only type",
	"no single object, a crowd of people",
	"no single object, numbers or data from the subject",
	"no single object, a field of light or color",
	"no single object, the surface of the place up close",
}

var fixedColorMethods = map[string]struct{}{
	"x-ray image": {}, "thermal camera image": {}, "night vision footage": {}, "infrared photo": {},
	"sonar scan": {}, "weather radar map": {}, "e-ink display": {}, "thermal receipt printer": {},
	"photocopy zine": {}, "LED dot matrix": {}, "airport departure board": {}, "security camera still": {},
}

func allMethods() []string {
	var out []string
	for _, items := range methodFamilies {
		out = append(out, items...)
	}
	return out
}

func familyOf(method string) string {
	for family, items := range methodFamilies {
		for _, m := range items {
			if m == method {
				return family
			}
		}
	}
	return ""
}
