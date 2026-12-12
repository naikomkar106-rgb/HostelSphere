// Shape bounded receipt text with the bundled HarfBuzz and Noto fonts.
const fs = require("node:fs");
const path = require("node:path");
const createModule = require("./hb.js");
const createHarfBuzz = require("./hbjs.js");

const fontNames = {
    Latin: "NotoSans-Regular",
    Devanagari: "NotoSansDevanagari-Regular",
    Kannada: "NotoSansKannada-Regular",
};

function script(character, previous) {
    if (/\p{Script_Extensions=Devanagari}/u.test(character)) return "Devanagari";
    if (/\p{Script_Extensions=Kannada}/u.test(character)) return "Kannada";
    if (/[\p{Mark}\u200c\u200d]/u.test(character)) return previous;
    return "Latin";
}

async function main() {
    const lines = JSON.parse(fs.readFileSync(0, "utf8"));
    const hb = createHarfBuzz(await createModule({wasmBinary: fs.readFileSync(path.join(__dirname, "hb.wasm"))}));
    const fonts = new Map();

    function fontFor(name) {
        if (!fonts.has(name)) {
            const blob = hb.createBlob(fs.readFileSync(path.join(__dirname, fontNames[name] + ".ttf")));
            const face = hb.createFace(blob, 0);
            const font = hb.createFont(face);
            face.destroy();
            blob.destroy();
            fonts.set(name, font);
        }
        return fonts.get(name);
    }

    try {
        const shaped = lines.map(line => {
            const runs = [];
            let name = "Latin";
            for (const character of line) {
                name = script(character, name);
                const current = runs.at(-1);
                if (current?.name === name) current.text += character;
                else runs.push({name, text: character});
            }
            return runs.map(run => {
                const buffer = hb.createBuffer();
                try {
                    buffer.addText(run.text);
                    buffer.guessSegmentProperties();
                    hb.shape(fontFor(run.name), buffer);
                    return [run.name, buffer.getGlyphInfosAndPositions().map(glyph => {
                        if (!glyph.codepoint) throw new Error("A bundled font lacks a glyph.");
                        return [glyph.codepoint, glyph.x_advance, glyph.x_offset, glyph.y_offset];
                    })];
                } finally {
                    buffer.destroy();
                }
            });
        });
        process.stdout.write(JSON.stringify(shaped));
    } finally {
        for (const font of fonts.values()) font.destroy();
    }
}

main().catch(() => {
    process.stderr.write("Receipt text shaping failed.\n");
    process.exitCode = 1;
});
