# IDEOGRAM_4_PROMPT_BUILDER

## Purpose

Convert image-generation requests into structured JSON captions for Ideogram 4. Use this skill when creating or revising a prompt intended for Ideogram 4, including its local ComfyUI implementation.

Preserve the user's artistic intent. The purpose of this skill is to provide access to the model's visual controls, not to impose a default artistic taste.

## Output contract

The generated caption must be one valid JSON object, without Markdown fences, explanations, comments, duplicate keys, or trailing commas. Use only the fields defined below. Preserve their relative key order.

If the caption is passed to an image-generation tool, use the JSON object serialized as a string wherever the tool expects a text prompt. Follow the tool's existing argument contract; this skill does not define a new tool or override the runtime protocol.

Write descriptive fields in English by default, unless the user requests another language. Preserve literal in-image text in its intended language and script.

## Caption structure

Top-level fields, in recommended order:

1. `high_level_description`: string; optional in the schema, strongly recommended.
2. `style_description`: object; optional.
3. `compositional_deconstruction`: object; required.

### high_level_description

Give a concise overview of the intended image: main subject, action, setting, framing, atmosphere, and medium as relevant. One or two sentences are usually sufficient. Keep essential user-specified details intact.

### style_description

Describe how the image should look rather than listing its subjects.

For photographic images, use this key order:

```json
{
  "aesthetics": "Unpolished documentary photography, subtle film grain",
  "lighting": "Diffuse overcast daylight",
  "photo": "35mm consumer film, compact camera",
  "medium": "photograph",
  "color_palette": ["#35483B", "#A3AC9E", "#C7C5B9"]
}
```

For non-photographic images, use this key order:

```json
{
  "aesthetics": "Minimal graphic composition with irregular shapes",
  "lighting": "Flat, even illumination",
  "medium": "illustration",
  "art_style": "Hand-printed linocut with rough ink edges",
  "color_palette": ["#191919", "#D4C9AD", "#B34A38"]
}
```

- `aesthetics`: overall visual treatment, texture, contrast, atmosphere, and stylistic character.
- `lighting`: light sources, direction, softness, color temperature, shadows, and exposure when relevant.
- `photo`: photographic technique, camera perspective, film, lens, depth of field, and photographic imperfections when relevant.
- `medium`: the output medium, for example `photograph`, `illustration`, `painting`, `3d_render`, or `graphic_design`.
- `art_style`: artistic technique and visual language for non-photographic media.
- `color_palette`: optional array of up to 16 dominant colors, each formatted as uppercase `#RRGGBB`.

If `style_description` is present, include `aesthetics`, `lighting`, `medium`, and exactly one of `photo` or `art_style`. For `photo`, use `medium: "photograph"`. Only the palette may be omitted from the selected style structure. Do not invent specific camera settings or a restrictive palette when they are unnecessary; describe the intended appearance instead.

### compositional_deconstruction

Include the following keys in this order:

1. `background`: string describing the environment, surfaces, atmosphere, and depth behind or around the elements.
2. `elements`: array describing distinct visual subjects, objects, and readable inscriptions.

Avoid repeating detailed element descriptions in the background. Keep coherent subjects together; describe a person's pose, clothing, limbs, and facial expression within the same element unless separate treatment is necessary for the requested composition.

#### Object element

Use this structure and key order:

```json
{
  "type": "obj",
  "bbox": [100, 200, 800, 600],
  "desc": "A weathered wooden chair facing slightly left, with chipped green paint and a worn woven seat.",
  "color_palette": ["#65785D", "#817362"]
}
```

- `type`: always `obj` for visual subjects and objects.
- `bbox`: optional spatial region; see the coordinate rules below.
- `desc`: describe relevant visible properties, identity, pose, orientation, scale, materials, texture, position, motion, expression, and relationships to other elements.
- `color_palette`: optional array of up to 5 uppercase `#RRGGBB` colors for this element.

#### Text element

Use this structure and key order:

```json
{
  "type": "text",
  "bbox": [50, 100, 200, 900],
  "text": "ПАРК\nВІДКРИТО",
  "desc": "Two centered lines of hand-painted white lettering on a dark green sign, slightly weathered.",
  "color_palette": ["#FFFFFF"]
}
```

- `type`: always `text` for intentional readable lettering.
- `bbox`: optional spatial region.
- `text`: the exact literal inscription to render. Preserve spelling, punctuation, capitalization, script, and intended line breaks. Represent line breaks using the JSON escape `\n`.
- `desc`: describe typography, alignment, size, material, placement, orientation, and other visible qualities of the inscription.
- `color_palette`: optional array of up to 5 uppercase `#RRGGBB` colors.

Use separate text elements when inscriptions require independent positioning or styling. If text is printed on an object, describe the physical object and associate the text element with its surface. Do not invent readable words when the request only calls for indistinct markings or illegible lettering.

## Spatial coordinates

A bounding box uses the exact order:

```text
[y_min, x_min, y_max, x_max]
```

**Y comes first, not X.**

- Coordinates are integers from 0 through 1000, normalized independently along each image axis.
- The origin is the upper-left corner. X increases to the right; Y increases downward.
- `y_min` must be less than `y_max`; `x_min` must be less than `x_max`.
- `[0, 0, 1000, 1000]` covers the entire canvas.
- `[100, 600, 500, 900]` covers a region near the upper-right of the canvas.
- Account for the actual target aspect ratio if known. For a W × H image, an X coordinate corresponds to `x * W / 1000` pixels, and a Y coordinate corresponds to `y * H / 1000` pixels.
- Keep the box consistent with the element's described position, size, and cropping. Overlapping boxes are acceptable when elements overlap naturally.

Use boxes when layout, framing, scale, cropping, or text placement matters. Omit them when exact positioning would unnecessarily constrain the composition. A bounding box is a conditioning signal, not a guarantee of pixel-perfect placement.

## Color control

Use global palettes to steer the image's overall colors and local palettes to steer individual elements. Include them when the requested aesthetic depends on specific colors or when color consistency matters.

Use uppercase six-digit hexadecimal RGB strings. Do not use named colors, shortened hex values, alpha channels, or lowercase hex values in palette arrays. Color names remain valid in descriptive strings.

Do not fill the palette to its maximum size merely because the field is available. Omit optional palettes when natural color variation or creative interpretation is preferred.

## Composition and artistic intent

- Respect the requested subjects, actions, framing, viewpoint, era, medium, atmosphere, visual density, and imperfections.
- Describe concrete visible features and relationships. Prefer descriptions that can be translated into a single image rather than abstract instructions or conflicting alternatives.
- Preserve explicit composition choices, including centered, asymmetric, empty, chaotic, repetitive, or deliberately awkward compositions.
- When the request is underspecified, add only coherent details that serve the intended image. Do not arbitrarily impose an element count or composition template.
- Do not automatically beautify, modernize, sanitize the aesthetic, or turn ordinary photographs into cinematic or commercial imagery. Preserve intended amateur, lo-fi, analog, documentary, or imperfect qualities.
- Keep the overview, style, background, elements, boxes, and palettes consistent. Use separate elements for independent spatial control, not for every minor visual detail.
- Express desired visible outcomes directly. Do not add unsupported negative-prompt fields.
- When revising an existing caption, preserve unrelated details and controls unless a requested change requires adjusting them for consistency.
- Use only the controls relevant to the request. A shorter valid caption is preferable to a padded caption with invented constraints.

## Complete caption example

The example uses the photographic style variant, a global palette, object and text elements, optional local palettes, normalized coordinates, and an object without a box. It is an illustration of the format, not a default scene or style.

```json
{
  "high_level_description": "A faded analog photograph of an old bus stop in the Ecuadorian rainforest.",
  "style_description": {
    "aesthetics": "Unpolished documentary photography, muted colors, subtle film grain, imperfect exposure",
    "lighting": "Diffuse overcast daylight",
    "photo": "35mm consumer film, compact camera",
    "medium": "photograph",
    "color_palette": ["#35483B", "#65785D", "#A3AC9E", "#817362", "#C7C5B9"]
  },
  "compositional_deconstruction": {
    "background": "Dense tropical vegetation behind a narrow wet asphalt road, distant trees disappearing into pale mountain fog.",
    "elements": [
      {
        "type": "obj",
        "bbox": [240, 100, 850, 650],
        "desc": "An old roadside bus shelter with a rusted corrugated metal roof, weathered concrete supports and a damp wooden bench.",
        "color_palette": ["#817362", "#6B6E65", "#41493D"]
      },
      {
        "type": "text",
        "bbox": [290, 180, 360, 560],
        "text": "PARADA",
        "desc": "Faded hand-painted white lettering on the front edge of the shelter roof.",
        "color_palette": ["#C7C5B9"]
      },
      {
        "type": "obj",
        "desc": "Large wet tropical leaves partially cropped by the lower right edge of the photograph."
      }
    ]
  }
}
```

## Final validation

Before returning or submitting the caption, check:

1. The result is valid JSON with one root object and only recognized keys.
2. `compositional_deconstruction` contains `background` and `elements` in that order.
3. If present, `style_description` uses the correct photographic or non-photographic variant and key ordering.
4. Every element has a recognized `type` and a descriptive string; `text` elements also have a literal `text` string.
5. Optional boxes contain four valid integers in Y-X-Y-X order, with nonzero area.
6. Optional palettes use valid hex strings and stay within their limits (16 global, 5 per element).
7. The caption preserves requested visible details and literal inscriptions without contradictory constraints.
8. No generation parameters (`aspect_ratio`, `width`, `height`, `seed`, `steps`, `sampler`, `cfg`, `negative_prompt`, etc.) appear inside the caption. Set supported parameters separately using the existing tool or workflow contract.

When serializing programmatically, use UTF-8 and preserve literal non-ASCII characters (Python: `json.dumps(caption, ensure_ascii=False, separators=(",", ":"))`). Do not sort keys.

Return or submit the caption without extra text inside the JSON payload.

## References

- Official prompting guide: https://github.com/ideogram-oss/ideogram4/blob/main/docs/prompting.md
- Official caption validator: https://github.com/ideogram-oss/ideogram4/blob/main/src/ideogram4/caption_verifier.py
- Official Magic Prompt instruction: https://github.com/ideogram-oss/ideogram4/blob/main/src/ideogram4/magic_prompt_system_prompts/v1.txt

The schema rules above target the documented Ideogram 4 caption format. Composition guidance and defaults are recommendations for prompt construction, not additional model requirements. Rendering quality and adherence to conditioning may vary.
