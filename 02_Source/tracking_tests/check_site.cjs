// Check the public file list and content hashes before Pages receives the site.
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const dist = path.resolve(process.argv[2]);

const pages = {
  'index.html': ['id="wf-columbina"', 'id="wf-hands"', 'id="wf-face"', 'data-character="sandrone"'],
  'columbina/index.html': ['id="wf-hands"', 'data-character="columbina"'],
  'layers/index.html': [],
  'layers/Columbina.html': [],
  '404.html': ['href="https://furinaaa-cancan.github.io/remlab-live2d-studio/"'],
};

test('both players and both layer viewers are present', () => {
  for (const [name, markers] of Object.entries(pages)) {
    const html = fs.readFileSync(path.join(dist, name), 'utf8');
    assert.ok(html.length, name);
    for (const marker of markers) assert.ok(html.includes(marker), name + ' missing ' + marker);
  }
});

test('every page has a title and an icon, and both players have a share picture that ships', () => {
  for (const name of Object.keys(pages)) {
    const html = fs.readFileSync(path.join(dist, name), 'utf8');
    assert.match(html, /<title>[^<]*REM Lab[^<]*<\/title>/, name);
    const icon = html.match(/<link rel="icon" type="image\/png" href="([^"]+)">/)[1];
    assert.ok(fs.existsSync(path.join(dist, path.basename(icon))), name + ' icon');
    if (!name.endsWith('index.html') || name.startsWith('layers')) continue;
    const share = html.match(/<meta property="og:image" content="https:[^"]+\/([^/"]+)">/)[1];
    assert.ok(fs.existsSync(path.join(dist, share)), name + ' share picture');
  }
});

test('only the expected Pages assets ship and each hash matches its bytes', () => {
  const expected = [
    'scene.bin', 'expression.bin', 'head3d.bin', 'columbina.bin', 'bundle.bin', 'loader.bin', 'face.bin',
    ...Array(3).fill('hand.bin'), ...Array(3).fill('pose.bin'), ...Array(4).fill('wasm.bin'),
    'line0.m4a', 'line1.m4a', 'line2.m4a',
    'nine.webp', 'nine.jpg', 'nine.mp4',
    'icon.png', 'share-sandrone.jpg', 'share-columbina.jpg',
    'wf-columbina.webp', 'wf-figures.webp', 'wf-layers.webp',
    'study-track.json', 'study-joint.mp4',
    ...['arm', 'finger', 'fist', 'lift0', 'lift1',
        's132', 's441', 's496', 'c132', 'c441', 'c496'].map(id => 'study-' + id + '.webp'),
    'sys-readings.json', 'sys-face.mp4', 'sys-story.mp4', 'sys-wind.mp4',
    ...['1', '2', '3', '4', '5', 'face-1', 'face-2', 'face-3', 'story-0', 'wind-0',
        'track-b', 'track-c', 'track-d', 'track-e', 'track-f', 'panel-sandrone', 'panel-columbina',
        'desk-panel', 'desk-columbina', 'desk-corner', 'batch-sheet'].map(id => 'sys-' + id + '.webp'),
  ];
  const assets = [];
  for (const name of fs.readdirSync(dist, {recursive: true})) {
    const file = path.join(dist, name);
    const stat = fs.lstatSync(file);
    if (stat.isDirectory()) continue;
    assert.ok(stat.isFile() && stat.size > 0, name);
    if (Object.hasOwn(pages, name.split(path.sep).join('/'))) continue;
    const hash = createHash('sha256').update(fs.readFileSync(file)).digest('hex').slice(0, 16);
    const match = /^([\w-]+)-([a-f0-9]{16})(\.[a-z0-9]+)$/.exec(name);
    assert.ok(match, 'Unexpected public file ' + name);
    assert.equal(match[2], hash, 'Content hash mismatch for ' + name);
    assets.push(match[1] + match[3]);
  }
  assert.deepEqual(assets.sort(), expected.sort());
});
