"""
Builds the Steam Workshop separators: section headers for mod descriptions.

Every separator is the same dark panel with a badge-style icon tile, a small kicker line and
the section title. The text is turned into outlines here, so the SVGs need no font to show
and every machine renders them the same.
"""

# Dependencies

import os
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import uharfbuzz

# Constants

SCRIPTS_DIRECTORY = Path(__file__).resolve().parent
ICONS_DIRECTORY = SCRIPTS_DIRECTORY / "icons"
OUTPUT_DIRECTORY = SCRIPTS_DIRECTORY.parent / "assets" / "workshop-separator"
SVG_NAMESPACE = "http://www.w3.org/2000/svg"

# Steam caps description images at 630px wide, so the vector is drawn at that size and
# the PNG at twice it, which stays sharp on high DPI screens once Steam scales it down.
WIDTH = 630
HEIGHT = 56
PNG_HEIGHT = 112

# Inter is free under the SIL Open Font License. Only the build needs it, since the text
# ends up as outlines, so it is looked up where Windows installs fonts instead of being
# kept in the repository.
FONT_PATHS = (
	Path(r"C:\Windows\Fonts\Inter-VariableFont_opsz,wght.ttf"),
	Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts" / "Inter-VariableFont_opsz,wght.ttf",
)

# Every separator in the set. The icon is the name of a Tabler icon in scripts/icons.
SECTIONS = (
	{"name": "description", "title": "Description", "kicker": "What this mod does", "icon": "file-description"},
	{"name": "contents", "title": "Contents", "kicker": "What's included", "icon": "package"},
	{"name": "compatibility", "title": "Compatibility", "kicker": "Other mods and versions", "icon": "puzzle"},
	{"name": "issues-bugs", "title": "Issues / Bugs", "kicker": "Known problems", "icon": "bug"},
	{"name": "credits", "title": "Credits", "kicker": "Who made this possible", "icon": "heart"},
)

# Panel colours. The fill is see-through black rather than a fixed colour, so the panel
# reads as a darker band on Steam's blue and on any other dark page alike.
PANEL_FILL_OPACITY = ".25"
BORDER_OPACITY = ".12"
TILE_TOP = "#2a475e"
TILE_BOTTOM = "#1b2f42"
KICKER_COLOUR = "#8f98a0"
TITLE_COLOUR = "#fff"

# Tile geometry, following the badge frame at 36 units: corners at a fifth of the side, a
# white border at 15% and the icon in the middle 70%.
TILE_X = 10
TILE_SIZE = 36
TILE_BORDER = 1.8
ICON_SIZE = TILE_SIZE * 0.7
ICON_STROKE = 1.75

# Text sizes, weights and tracking in SVG units. The baselines put the two lines' cap
# heights centred in the panel.
TEXT_X = 58
KICKER = {"size": 10, "weight": 600, "tracking": 1.2, "baseline": 22}
TITLE = {"size": 19, "weight": 700, "tracking": 0.2, "baseline": 42}

# Private functions

def formatNumber(value: float) -> str:
	# Two decimals is a hundredth of a pixel at 1x, well past what anyone can see
	return f"{value:.2f}".rstrip("0").rstrip(".")


class PathPen:
	"""Collects a glyph outline as SVG path data, moved and scaled into place.

	HarfBuzz hands outlines over in font units with y pointing up, while SVG has y pointing
	down, so every point is flipped around the baseline on the way in."""

	def __init__(self, x: float, baseline: float, scale: float) -> None:
		self.x = x
		self.baseline = baseline
		self.scale = scale
		self.commands: list[str] = []

	def point(self, point: tuple[float, float]) -> str:
		return f"{formatNumber(self.x + point[0] * self.scale)} {formatNumber(self.baseline - point[1] * self.scale)}"

	def moveTo(self, point: tuple[float, float]) -> None:
		self.commands.append(f"M{self.point(point)}")

	def lineTo(self, point: tuple[float, float]) -> None:
		self.commands.append(f"L{self.point(point)}")

	def curveTo(self, *points: tuple[float, float]) -> None:
		self.commands.append("C" + " ".join(self.point(point) for point in points))

	def qCurveTo(self, *points: tuple[float, float]) -> None:
		# HarfBuzz splits every quadratic into single segments, one control point each
		self.commands.append("Q" + " ".join(self.point(point) for point in points))

	def closePath(self) -> None:
		self.commands.append("Z")


def findFont() -> Path:
	for path in FONT_PATHS:
		if path.exists():
			return path

	raise FileNotFoundError("Inter is not installed, get it from https://rsms.me/inter/ to build the separators")


def outlineText(fontPath: Path, text: str, x: float, style: dict) -> str:
	"""Shapes a line of text with Inter and returns its outline as SVG path data."""
	font = uharfbuzz.Font(uharfbuzz.Face(uharfbuzz.Blob.from_file_path(str(fontPath))))
	# The optical size follows the text size, so the small kicker gets Inter's looser,
	# sturdier small-text cut instead of the display one.
	font.set_variations({"wght": style["weight"], "opsz": min(max(style["size"], 14), 32)})

	# Shape the text so kerning and ligatures apply, which placing glyphs by their
	# advances alone would miss
	buffer = uharfbuzz.Buffer()
	buffer.add_str(text)
	buffer.guess_segment_properties()
	uharfbuzz.shape(font, buffer, {"kern": True, "liga": True})

	# Draw every glyph at its shaped position, with the tracking added after each one
	scale = style["size"] / font.face.upem
	pen = PathPen(x, style["baseline"], scale)
	for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
		pen.x = x + position.x_offset * scale
		font.draw_glyph_with_pen(info.codepoint, pen)
		x += position.x_advance * scale + style["tracking"]

	return "".join(pen.commands)


def readIcon(name: str) -> list[ElementTree.Element]:
	"""Returns the drawing paths of a Tabler icon, without its invisible bounding box."""
	root = ElementTree.parse(ICONS_DIRECTORY / f"{name}.svg").getroot()
	return [
		ElementTree.Element(f"{{{SVG_NAMESPACE}}}path", {"d": child.get("d")})
		for child in root.iter(f"{{{SVG_NAMESPACE}}}path")
		if child.get("stroke") != "none"
	]


def add(parent: ElementTree.Element, tag: str, attributes: dict[str, str]) -> ElementTree.Element:
	return ElementTree.SubElement(parent, f"{{{SVG_NAMESPACE}}}{tag}", attributes)


def createSeparator(fontPath: Path, section: dict, vectorPath: Path) -> None:
	"""Writes the vector separator for one section."""
	ElementTree.register_namespace("", SVG_NAMESPACE)
	root = ElementTree.Element(f"{{{SVG_NAMESPACE}}}svg", {
		"width": str(WIDTH),
		"height": str(HEIGHT),
		"fill": "none",
		"viewBox": f"0 0 {WIDTH} {HEIGHT}",
	})

	# The panel, with its hairline drawn half a unit in so it stays inside the image
	add(root, "rect", {
		"width": str(WIDTH - 1),
		"height": str(HEIGHT - 1),
		"x": ".5",
		"y": ".5",
		"fill": "#000",
		"fill-opacity": PANEL_FILL_OPACITY,
		"stroke": "#fff",
		"stroke-opacity": BORDER_OPACITY,
		"rx": "8",
	})

	# The icon tile, drawn like a badge: a gradient square with its border inside the edge
	tileY = (HEIGHT - TILE_SIZE) / 2
	add(root, "rect", {
		"width": str(TILE_SIZE),
		"height": str(TILE_SIZE),
		"x": str(TILE_X),
		"y": formatNumber(tileY),
		"fill": "url(#a)",
		"rx": formatNumber(TILE_SIZE / 5),
	})
	add(root, "rect", {
		"width": formatNumber(TILE_SIZE - TILE_BORDER),
		"height": formatNumber(TILE_SIZE - TILE_BORDER),
		"x": formatNumber(TILE_X + TILE_BORDER / 2),
		"y": formatNumber(tileY + TILE_BORDER / 2),
		"stroke": "#fff",
		"stroke-opacity": ".15",
		"stroke-width": formatNumber(TILE_BORDER),
		"rx": formatNumber(TILE_SIZE / 5 - TILE_BORDER / 2),
	})

	# The icon, scaled from Tabler's 24 unit grid into the middle of the tile. The stroke is
	# set in grid units, so it is divided by the scale to come out at ICON_STROKE.
	iconScale = ICON_SIZE / 24
	iconOffset = (TILE_SIZE - ICON_SIZE) / 2
	shadowGroup = add(root, "g", {"filter": "url(#b)"})
	icon = add(shadowGroup, "g", {
		"stroke": "#fff",
		"stroke-width": formatNumber(ICON_STROKE / iconScale),
		"stroke-linecap": "round",
		"stroke-linejoin": "round",
		"transform": f"matrix({formatNumber(iconScale)} 0 0 {formatNumber(iconScale)} {formatNumber(TILE_X + iconOffset)} {formatNumber(tileY + iconOffset)})",
	})
	icon.extend(readIcon(section["icon"]))

	# The kicker and the title, as outlines
	add(root, "path", {"fill": KICKER_COLOUR, "d": outlineText(fontPath, section["kicker"].upper(), TEXT_X, KICKER)})
	add(root, "path", {"fill": TITLE_COLOUR, "d": outlineText(fontPath, section["title"], TEXT_X, TITLE)})

	# The tile gradient and the icon shadow, the same soft 25% glow the badges use
	definitions = add(root, "defs", {})
	gradient = add(definitions, "linearGradient", {
		"id": "a",
		"x1": "0",
		"x2": "0",
		"y1": formatNumber(tileY),
		"y2": formatNumber(tileY + TILE_SIZE),
		"gradientUnits": "userSpaceOnUse",
	})
	add(gradient, "stop", {"stop-color": TILE_TOP})
	add(gradient, "stop", {"offset": "1", "stop-color": TILE_BOTTOM})

	shadowFilter = add(definitions, "filter", {
		"id": "b",
		"width": str(TILE_SIZE),
		"height": str(TILE_SIZE),
		"x": str(TILE_X),
		"y": formatNumber(tileY),
		"color-interpolation-filters": "sRGB",
		"filterUnits": "userSpaceOnUse",
	})
	add(shadowFilter, "feFlood", {"flood-opacity": "0", "result": "BackgroundImageFix"})
	add(shadowFilter, "feColorMatrix", {"in": "SourceAlpha", "result": "hardAlpha", "values": "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 127 0"})
	add(shadowFilter, "feOffset", {})
	add(shadowFilter, "feGaussianBlur", {"stdDeviation": "1.8"})
	add(shadowFilter, "feComposite", {"in2": "hardAlpha", "operator": "out"})
	add(shadowFilter, "feColorMatrix", {"values": "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.25 0"})
	add(shadowFilter, "feBlend", {"in2": "BackgroundImageFix", "result": "shadow"})
	add(shadowFilter, "feBlend", {"in": "SourceGraphic", "in2": "shadow", "result": "shape"})

	# Write in the same layout as the badges: tabs, tight self-closing tags, one newline
	tree = ElementTree.ElementTree(root)
	ElementTree.indent(tree, space="\t")
	text = ElementTree.tostring(root, encoding="unicode").replace(" />", "/>")
	vectorPath.parent.mkdir(parents=True, exist_ok=True)
	vectorPath.write_text(text + "\n", encoding="utf-8", newline="\n")

# Public API

def createSeparators() -> list[Path]:
	"""Writes every separator's vector and returns their paths, ready to render."""
	fontPath = findFont()
	vectorPaths = []
	for section in SECTIONS:
		vectorPath = OUTPUT_DIRECTORY / f"{section['name']}_vector.svg"
		createSeparator(fontPath, section, vectorPath)
		vectorPaths.append(vectorPath)

	return vectorPaths
