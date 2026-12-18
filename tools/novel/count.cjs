// The payloads are UTF-8 strings. Parsing their inner JSON in JS would round large u64 values.
const fs = require('node:fs');
const { get_encoding } = require('tiktoken');
const enc = get_encoding('o200k_base');
try {
  const texts = JSON.parse(fs.readFileSync(0, 'utf8'));
  process.stdout.write(JSON.stringify(texts.map(text => enc.encode(text).length)));
} finally {
  enc.free();
}
