// Build REM Lab Studio for Windows from the official Electron runtime. Runs on
// macOS, Linux or Windows; nothing here needs Windows itself.
//
//   node tools/package-win.mjs [--arch x64|arm64] [target folder]   (default: out/)
//
// Writes into the target folder:
//   REM Lab Studio/                          the app; runs from any folder
//   REMLab-Studio-<version>-win-<arch>.zip   that folder, zipped
//   REMLab-Studio-<version>-win-<arch>-setup.exe
//                                            the installer, when NSIS (makensis)
//                                            is installed: tools/installer.nsi
//
// 哥伦比娅's page comes from tools/prepare-columbina.py, as for the Mac app
// (REMLAB_DESKTOP_SITE takes it from an already built site; REMLAB_DESKTOP_BUILT=1
// uses build/site as it is). The runtime is kept in build/electron-cache and
// checked against the checksums that come with the electron package.
// ELECTRON_MIRROR downloads it from a mirror, with the same check.
import {createRequire} from 'node:module';
import {execFileSync, spawnSync} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {promisify} from 'node:util';
import zlib from 'node:zlib';
import {downloadArtifact} from '@electron/get';
import * as ResEdit from 'resedit';

const require = createRequire(import.meta.url);
const {extract} = require('@electron-internal/extract-zip');
const HERE = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PLAYER = path.join(HERE, '..', '01_Player');
const NAME = 'REM Lab Studio', FILE = 'REMLab-Studio', PUBLISHER = 'REM Lab';
const {version} = require('../package.json');
const electron = require('electron/package.json').version;

const args = process.argv.slice(2);
let arch = 'x64', target = path.join(HERE, 'out');
while (args.length) {
  const a = args.shift();
  if (a === '--arch') arch = args.shift(); else target = path.resolve(a);
}
if (!['x64', 'arm64'].includes(arch)) throw new Error('--arch 只能是 x64 或 arm64');
const say = (...t) => console.log(...t);

// What the app is made of: the same files as tools/package-mac.sh, with the
// Windows notification-area icons in place of the Mac menu-bar one.
const APP = ['package.json', 'main.js', 'preload.js', 'self-check.js', 'page/desktop.js', 'page/desktop.css',
             'bar/bar.html', 'bar/bar.css', 'bar/bar.js', 'bar/preload.js',
             'assets/tray-white.ico', 'assets/tray-dark.ico', 'assets/avatar-sandrone.png', 'assets/avatar-columbina.png'];
// Chromium's own texts (right-click menus and the like); it falls back to en-US.
const LOCALES = ['zh-CN.pak', 'zh-TW.pak', 'en-US.pak'];

const copy = (from, to) => { fs.mkdirSync(path.dirname(to), {recursive: true}); fs.copyFileSync(from, to); };
// Every file under a folder, as paths with /. The external drive (exFAT) adds
// ._ files, which are not part of the app.
const walk = (dir, base = dir) => fs.readdirSync(dir, {withFileTypes: true}).filter(e => !e.name.startsWith('._') && e.name !== '.DS_Store')
  .flatMap(e => e.isDirectory() ? walk(path.join(dir, e.name), base) : [path.relative(base, path.join(dir, e.name)).split(path.sep).join('/')]).sort();

// ---------------------------------------------------------------- the pages
for (const page of ['index.html', 'Live.html'])
  if (!fs.existsSync(path.join(PLAYER, page))) throw new Error(`缺少 01_Player/${page}`);
const SITE = path.join(HERE, 'build', 'site');
if (!process.env.REMLAB_DESKTOP_BUILT) {
  const site = process.env.REMLAB_DESKTOP_SITE;
  execFileSync(process.platform === 'win32' ? 'python' : 'python3',
               [path.join(HERE, 'tools', 'prepare-columbina.py'), ...(site ? ['--dist', site] : [])], {stdio: 'inherit'});
}
if (!fs.existsSync(path.join(SITE, 'columbina', 'index.html'))) throw new Error('没有生成哥伦比娅的页面');

// ---------------------------------------------------------------- the runtime
const scratch = path.join(HERE, 'build', 'tmp');
fs.mkdirSync(scratch, {recursive: true});
const runtime = await downloadArtifact({
  version: electron, artifactName: 'electron', platform: 'win32', arch,
  cacheRoot: path.join(HERE, 'build', 'electron-cache'), tempDirectory: scratch, checksums: require('electron/checksums.json')
});
say(`Electron ${electron} win32-${arch}`);

// ---------------------------------------------------------------- the app
const dir = path.join(target, NAME), work = path.join(target, `.${NAME}.building`);
fs.rmSync(work, {recursive: true, force: true});
fs.mkdirSync(work, {recursive: true});
await extract(runtime, {dir: work});
fs.rmSync(path.join(work, 'resources', 'default_app.asar'), {force: true});
for (const f of fs.readdirSync(path.join(work, 'locales'))) if (!LOCALES.includes(f)) fs.rmSync(path.join(work, 'locales', f), {force: true});
fs.renameSync(path.join(work, 'LICENSE'), path.join(work, 'LICENSE.electron.txt'));
for (const f of APP) copy(path.join(HERE, f), path.join(work, 'resources', 'app', f));
for (const f of ['index.html', 'Live.html']) copy(path.join(PLAYER, f), path.join(work, 'resources', 'player', f));
for (const f of walk(SITE)) copy(path.join(SITE, f), path.join(work, 'resources', 'player', 'site', f));
// Notepad on older Windows wants CRLF line ends and a byte-order mark.
const guide = fs.readFileSync(path.join(HERE, 'win', '使用说明.txt'), 'utf8').replace(/\r?\n/g, '\r\n').replaceAll('{version}', version);
fs.writeFileSync(path.join(work, '使用说明.txt'), '\ufeff' + guide);

// The executable: its name, icon and the details shown in Explorer, Task
// Manager and the login items.
{
  const from = path.join(work, 'electron.exe'), to = path.join(work, `${NAME}.exe`);
  const exe = ResEdit.NtExecutable.from(fs.readFileSync(from), {ignoreCert: true});
  const res = ResEdit.NtExecutableResource.from(exe);
  const icons = ResEdit.Data.IconFile.from(fs.readFileSync(path.join(HERE, 'assets', 'AppIcon.ico')));
  const group = ResEdit.Resource.IconGroupEntry.fromEntries(res.entries)[0];
  ResEdit.Resource.IconGroupEntry.replaceIconsForResource(res.entries, group.id, group.lang, icons.icons.map(i => i.data));
  const info = ResEdit.Resource.VersionInfo.fromEntries(res.entries)[0];
  const [language] = info.getAllLanguagesForStringValues();
  info.setFileVersion(version, language.lang);
  info.setProductVersion(version, language.lang);
  info.setStringValues(language, {
    FileDescription: NAME, ProductName: NAME, CompanyName: PUBLISHER, InternalName: NAME, OriginalFilename: `${NAME}.exe`,
    LegalCopyright: 'REM Lab. Noncommercial use only.', FileVersion: version, ProductVersion: version
  });
  info.removeStringValue(language, 'SquirrelAwareVersion');
  info.outputToResourceEntries(res.entries);
  res.outputResource(exe);
  fs.writeFileSync(to, Buffer.from(exe.generate()));
  fs.rmSync(from);
}
for (const f of fs.readdirSync(work)) if (f.startsWith('._')) fs.rmSync(path.join(work, f), {force: true});
fs.rmSync(dir, {recursive: true, force: true});
fs.renameSync(work, dir);
const files = walk(dir), total = files.reduce((n, f) => n + fs.statSync(path.join(dir, f)).size, 0);
say(`应用：${dir}（${files.length} 个文件，${(total / 1e6).toFixed(0)} MB）`);

// ---------------------------------------------------------------- the zip
// Written here so that it is the same on every system: names in UTF-8, one
// folder at the top.
const zip = path.join(target, `${FILE}-${version}-win-${arch}.zip`);
{
  const deflate = promisify(zlib.deflateRaw), now = new Date(), out = fs.openSync(zip, 'w');
  const date = (now.getFullYear() - 1980) << 9 | (now.getMonth() + 1) << 5 | now.getDate();
  const time = now.getHours() << 11 | now.getMinutes() << 5 | now.getSeconds() >> 1;
  let at = 0;
  const write = b => { fs.writeSync(out, b); at += b.length; };
  const central = [];
  const packed = files.map(f => async () => {
    const data = fs.readFileSync(path.join(dir, f)), small = await deflate(data, {level: 9});
    return {f, crc: zlib.crc32(data), size: data.length, method: small.length < data.length ? 8 : 0, body: small.length < data.length ? small : data};
  });
  const next = [];
  while (packed.length || next.length) {
    while (next.length < 4 && packed.length) next.push(packed.shift()());
    const {f, crc, size, method, body} = await next.shift();
    const name = Buffer.from(`${NAME}/${f}`), offset = at;
    const common = Buffer.alloc(26);   // from "version needed" to "extra length"
    [[20, 0], [0x0800, 2], [method, 4], [time, 6], [date, 8]].forEach(([v, o]) => common.writeUInt16LE(v, o));
    [[crc, 10], [body.length, 14], [size, 18]].forEach(([v, o]) => common.writeUInt32LE(v, o));
    common.writeUInt16LE(name.length, 22);
    write(Buffer.from('504b0304', 'hex')); write(common); write(name); write(body);
    const tail = Buffer.alloc(14);     // comment length, disk, attributes, offset
    tail.writeUInt32LE(offset, 10);
    central.push(Buffer.concat([Buffer.from('504b01021400', 'hex'), common, tail, name]));
  }
  const start = at;
  central.forEach(write);
  const end = Buffer.alloc(22);
  end.write('504b0506', 'hex');
  end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(at - start, 12); end.writeUInt32LE(start, 16);
  write(end);
  fs.closeSync(out);
}
say(`压缩包：${zip}（${(fs.statSync(zip).size / 1e6).toFixed(0)} MB）`);

// ---------------------------------------------------------------- the installer
const nsis = process.env.MAKENSIS || 'makensis';
if (spawnSync(nsis, [process.platform === 'win32' ? '/VERSION' : '-VERSION']).status === 0) {
  const setup = path.join(target, `${FILE}-${version}-win-${arch}-setup.exe`), flag = process.platform === 'win32' ? '/' : '-';
  execFileSync(nsis, [`${flag}V2`, `${flag}INPUTCHARSET`, 'UTF8', `${flag}DVERSION=${version}`, `${flag}DAPP=${dir}`, `${flag}DOUT=${setup}`,
                      `${flag}DICON=${path.join(HERE, 'assets', 'AppIcon.ico')}`, path.join(HERE, 'tools', 'installer.nsi')],
               // Outside Windows makensis crashes on the Chinese file name without a UTF-8 locale.
               {stdio: 'inherit', env: process.platform === 'win32' ? process.env : {...process.env, LC_ALL: process.platform === 'darwin' ? 'en_US.UTF-8' : 'C.UTF-8'}});
  say(`安装程序：${setup}（${(fs.statSync(setup).size / 1e6).toFixed(0)} MB）`);
} else say('没有找到 makensis（NSIS），没有做安装程序；压缩包解压就能用。');
