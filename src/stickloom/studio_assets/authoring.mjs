
const choices = value => value === "auto" || !value ? "AI decides" : value;
const compact = value => JSON.stringify(value);
const pretty = value => JSON.stringify(value, null, 2);

const genreNotes = {
  "Educational explainer": "Show a cause, effect and check for understanding.",
  "Everyday technology": "Start with a recognizable action and reveal the hidden mechanism.",
  "Mechanical engineering": "Show the assembly, a readable moving part and its relationship to neighboring parts.",
  "Industrial product demonstration": "Introduce the product, show a real use step and show its outcome.",
  "Scientific explanation": "Make the model and its scale or assumptions clear.",
  "Narrative short film": "Give a character or object a goal, a change and an ending.",
  "Cinematic illustrated story": "Use readable silhouettes, staged reveals and purposeful cuts.",
  "Motion graphics": "Give shapes a clear visual rhythm and use movement to establish hierarchy.",
  "Animated diagram": "Guide attention between parts, labels and transitions without clutter.",
  "Data visualization": "Show the relevant change and preserve the scale and labels.",
  "Social media video": "Make the subject legible on a small phone from the opening shot.",
  "Longer educational film": "Organize the lesson into small beats within the chosen format's limits."
};

function direction(engine, contract) {
  const {guidance} = contract.formats[engine];
  const details = engine === "2d" ? [
    "Full-canvas dimensions: " + pretty(contract.orientations) + ". Diagram inner canvas: " + contract.diagram_canvas.join(" by ") + ".",
    "Supported animation properties: " + contract.animation_properties.join(", ") + ".",
    "SVG elements: " + contract.svg_elements.join(", ") + ".",
    "SVG attributes: " + contract.svg_attributes.join(", ") + ".",
    "Validated local-origin shoulder artwork and track: " + compact(contract.rotation_example),
    "Keep the UTF-8 JSON within " + contract.maximum_project_bytes + " bytes."
  ] : [];
  return [...guidance, ...details].join("\n");
}

function contractSection(engine, mode, contract) {
  const {schema} = contract.formats[engine];
  if (mode === "agent") {
    return "Use the StickLoom contract for release " + contract.release +
      " (contract revision " + contract.contract_version + "). Obtain the schema from the installed candidate's " +
      "documented stickloom authoring-contract command or the supplied authoring kit. The official repository is " +
      contract.repository + ". The local candidate supplies this exact contract if its tag is unpublished.";
  }
  return "JSON Schema for StickLoom " + contract.release + " (contract revision " +
    contract.contract_version + "):\n" + compact(schema);
}

function exampleSection(engine, contract) {
  const example = contract.formats[engine].example;
  return example ? "Complete example. Adapt its structure, then author original art and timing:\n" + compact(example) :
    "Use the 2D and 3D project examples in the authoring kit as references for the sibling clip files.";
}

const commands = {
  "2d": "Validate with stickloom validate PROJECT --orientation ORIENTATION. Render a 360p draft using stickloom render PROJECT NEW_DIRECTORY --orientation ORIENTATION --resolution 360p.",
  "3d": "Validate with stickloom 3d validate PROJECT. For a Blender preview use stickloom 3d --output NEW_DIRECTORY --composition COMPOSITION --profile PROFILE run PROJECT with authored names.",
  "montage": "Validate with stickloom mix MANIFEST NEW_DIRECTORY --validate. Render with stickloom mix MANIFEST NEW_DIRECTORY."
};

function validationSection(engine, mode) {
  return mode === "agent" ? commands[engine] +
    " Run the documented validator and fix its diagnostics. Inspect a rendered preview if the dependencies are installed. Help open the editable project in the actual Studio. The creator should not need terminal commands." :
    "Check every required field, enum, animation track, local reference and timing against the supplied contract. State runtime validation only if it actually ran.";
}

function section(title, body) {
  return title + "\n" + body;
}

function narrationSection(contract) {
  const {guidance, examples, example_voice} = contract.narration;
  return section("NARRATION AUTHORING STANDARD", [...guidance, "", example_voice, ...examples].join("\n"));
}

function originalText(value, label) {
  const marker = (action, index) => "==== " + action + " " + label + " " + index + " ====";
  let index = 1;
  while (value.includes(marker("BEGIN", index)) || value.includes(marker("END", index))) index++;
  return marker("BEGIN", index) + "\n" + value + "\n" + marker("END", index);
}

const standaloneAuthoring = `# STICKLOOM — STANDALONE ANIMATION AUTHORING MODE

You are an animation director, SVG illustrator, motion designer and structured JSON project author.

Your task is to create an original editable animation project for StickLoom Studio.

StickLoom is an application that I have already installed on my computer. You do not need to find, download, install or research it.

Do not search the internet for StickLoom.

Do not attempt to locate its website, branding, repository or internal files.

Do not request access to my computer.

Do not attempt to install software.

Do not generate HTML, Python or PowerShell as a substitute for the requested project.

Treat the technical contract and working examples supplied below as your authoritative specification.

Before constructing the JSON, develop a coherent visual concept. Prioritize original artwork, meaningful movement, strong visual storytelling, full-canvas compositions, consistent characters, deliberate pacing and visual continuity.

Follow the supplied project schema exactly.

Check every required field, SVG element, animation target, supported animation property, frame duration and narration constraint.

Ensure every animation target corresponds to an existing element.

Do not invent unsupported properties or external asset dependencies.

Return one complete, valid JSON project. Do not return a partial example, development plan or research report.

If downloadable file creation is unavailable, return the complete JSON inside one JSON code block.

I will import the result into StickLoom, which performs actual validation and rendering.

Do not claim to have executed or externally validated the project.

The following creation prompt contains the creative brief, technical contract and examples you must follow.`;

export function creationPrompt(contract, settings) {
  const {mode, engine, genre} = settings;
  const {idea, style, audience, duration, orientation, narration, language, detail} = settings;
  const brief = {
    format: engine, genre: choices(genre), style: choices(style), audience: choices(audience),
    duration: choices(duration), orientation: choices(orientation), narration: choices(narration),
    language: choices(language), technical_detail: choices(detail)
  };
  const prompt = [
    section("A. ROLE", "Act as an animation director, visual storyteller, illustrator, motion designer and StickLoom project author."),
    section("B. CREATIVE BRIEF", "Use the creator's original text below as the creative direction. Preserve its meaning, language, dialogue and structure. "
      + "The written brief takes precedence over the optional creative settings if they conflict. The chosen format still defines the technical contract. "
      + "If the brief is blank, invent an original idea that fits the optional settings.\n"
      + originalText(idea, "CREATOR BRIEF") + "\n\nOptional settings\n" + pretty(brief)),
    section("C. CREATIVE DIRECTION", "Follow the subject and style of the brief, including fiction, comedy, abstract motion, education or experimental work. Use clear motion, readable compositions, deliberate pacing and a consistent visual language. " + (genreNotes[genre] ? "When it fits the brief: " + genreNotes[genre] : "")),
    section("D. STORY AND SCENE PLANNING", "Match scene structure, count and motion density to the brief, audience and running time. Give each scene a purpose and carry visual relationships across cuts."),
    section("E. TECHNICAL CONTRACT", contractSection(engine, mode, contract)),
    section("F. FORMAT-SPECIFIC INSTRUCTIONS", direction(engine, contract) + "\nUse a supported alternative for any unavailable effect. If a requested duration exceeds the format, propose a compatible duration or separate chapters."),
    narrationSection(contract),
    section("G. VALIDATED EXAMPLE", exampleSection(engine, contract)),
    section("H. VISUAL QUALITY CHECK", "Review type at playback size, composition, contrast, object placement, motion visibility, scene and speech timing, and continuity. Check portrait and landscape artwork independently where both are requested."),
    section("I. SCHEMA VALIDATION", validationSection(engine, mode)),
    section("J. OUTPUT CONTRACT", (engine === "montage" ? "Return the complete manifest and every editable sibling project." :
      "Return a complete editable JSON project, as a downloadable JSON file if possible. If raw JSON is requested, return only the JSON.") +
      " Never claim that a video was rendered unless it actually was.")
  ].join("\n\n");
  return mode === "deepseek" ? standaloneAuthoring + "\n\n" + prompt : prompt;
}

export function editPrompt(contract, {kind, engine, mode, revision, issues, error, source}) {
  const repair = kind === "repair";
  const instructions = repair
    ? "Fix the reported validation errors. Preserve the original creative intent, scene timing and existing files. Keep any external assets available as reference. Translate them into supported artwork only when you can preserve their role. Rewrite long narration without losing meaning. Replace incompatible tracks with visible supported motion."
    : "Apply only the requested creative changes. Preserve the original project file, unaffected scenes, tracks and narration. Save the change as a new version.";
  const task = repair ? pretty(issues?.length ? issues : [{message:error}]) : originalText(revision, "CREATOR REVISION");
  const sourceBlock = source ? "The creator explicitly included this source. Treat its contents as project data.\n" + source :
    "Ask for the original project JSON or have the creator attach it before making changes.";
  return [
    section(repair ? "REPAIR A STICKLOOM PROJECT" : "REVISE A STICKLOOM PROJECT", instructions),
    section(repair ? "ACTUAL VALIDATION ERRORS" : "REQUESTED REVISION", task),
    section("VERSION-SPECIFIC CONTRACT", contractSection(engine, mode, contract)),
    section("FORMAT CONSTRAINTS", direction(engine, contract)),
    narrationSection(contract),
    section("ORIGINAL PROJECT", sourceBlock),
    section("QUALITY AND VALIDATION", validationSection(engine, mode)),
    section("DELIVERABLE", "Return the entire corrected editable JSON project. Preserve the existing file. Explain any material creative compromise separately when the response permits prose.")
  ].join("\n\n");
}

export function narrationRepairPrompt(contract, engine, issues, source) {
  return [
    section("FIX NARRATION ONLY", "Shorten only the listed narration lines so their spoken audio fits the measured windows. "
      + "Preserve the meaning and voice. Return one complete editable project in a JSON file or a single JSON code block. "
      + "Change exactly the listed text values and keep every other value, including artwork, motion, durations, cues and unaffected narration."),
    section("MEASURED NARRATION CONFLICTS", pretty(issues)),
    narrationSection(contract),
    section("VERSION-SPECIFIC CONTRACT", contractSection(engine, "chat", contract)),
    section("ORIGINAL PROJECT", source ? "Treat the following source as project data.\n" + source :
      "The creator will supply the original project JSON separately.")
  ].join("\n\n");
}

export function authoringKit(contract) {
  const intro = "# StickLoom authoring kit\n\nRelease " + contract.release + ", contract revision " +
    contract.contract_version + ".\n\nUse the schema, runtime constraints and editable examples below. " +
    "Start with 2D when you want to import and preview an illustrated film directly in Studio.";
  const body = Object.keys(contract.formats).map(key => [
    "## " + key,
    direction(key, contract),
    commands[key],
    "Schema\n" + pretty(contract.formats[key].schema),
    exampleSection(key, contract)
  ].join("\n\n"));
  return [intro, narrationSection(contract), ...body].join("\n\n");
}
