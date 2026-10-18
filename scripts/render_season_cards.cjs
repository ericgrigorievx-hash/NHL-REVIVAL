// Render special collections with the Hockey Card Studio renderer and themes from card_themes.js.
//   node scripts/render_season_cards.cjs <studio dist> <photo dir> [<photo dir> ...] <out dir>
// COLLECTIONS=first_ice,nhl_make,cap_hit (default: all three); allstar renders data/allstar_cards.json
// with the All★Star template (card-studio/dist/allstar.js, one sky per team). Output: <id>__L<level>.png;
// import with: python scripts/build_season_cards.py --from-png <out dir>
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {createCanvas, loadImage, GlobalFonts} = require('@napi-rs/canvas');

const [studio, ...rest] = process.argv.slice(2);
const out = rest.pop();
const photoDirs = rest;
const root = path.resolve(__dirname, '..');
const THEME = {first_ice: 'firstice', nhl_make: 'nhlmake', cap_hit: 'caphit'};
const wanted = (process.env.COLLECTIONS || Object.keys(THEME).join(',')).split(',');
GlobalFonts.registerFromPath(path.join(studio, 'assets/Termina-Black.otf'), 'Termina');
GlobalFonts.registerFromPath(path.join(root, 'src/hockey_bot/bot/assets/InterDisplay-Bold.ttf'), 'Arial');

const source = fs.readFileSync(path.join(studio, 'app.js'), 'utf8');
// FACEOFF Make cards credit their creator (catalog field "maker"); the studio badge says
// «CREATED BY PLAYER», so the text is swapped for a context variable set per card.
const renderer = source
  .slice(0, source.indexOf('\nfunction render(){'))
  .replace("roundRect(ctx,-160,-39,320,78,12,'#f3efff');drawText(ctx,'CREATED BY PLAYER',0,12,23,'#2b185c',280,",
    `roundRect(ctx,-200,-39,400,78,12,'#f3efff');drawText(ctx,MAKER,0,12,23,'#2b185c',360,`);
const ctx = vm.createContext({console, URLSearchParams, location: {search: ''}});
vm.runInContext('var MAKER = "CREATED BY PLAYER";\n' + renderer + '\nthis.state=state;', ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, 'card_themes.js'), 'utf8'), ctx);

function findPhoto(key) {
  if (!key) return null;
  for (const dir of photoDirs) {
    const file = path.join(dir, key + '.png');
    if (fs.existsSync(file)) return file;
  }
  throw new Error('photo not found: ' + key);
}

(async () => {
  const catalog = JSON.parse(fs.readFileSync(path.join(root, 'data/catalog.json'), 'utf8'));
  const cards = catalog.cards.filter(c => wanted.includes(c.collection));
  if (wanted.includes('allstar')) {
    ctx.AS_BG = {};
    for (const team of ['rus', 'world', 'ural', 'u23']) {
      ctx.AS_BG['as_' + team] = await loadImage(path.join(studio, `assets/allstar_${team}.jpg`));
    }
    vm.runInContext(fs.readFileSync(path.join(studio, 'allstar.js'), 'utf8'), ctx);
    const seed = JSON.parse(fs.readFileSync(path.join(root, 'data/allstar_cards.json'), 'utf8'));
    for (const c of seed.cards) cards.push({...c, collection: 'allstar'});
  }
  fs.mkdirSync(out, {recursive: true});
  for (const card of cards) {
    const key = card.photo_key !== undefined ? card.photo_key : card.id.split(':')[1];
    const photo = findPhoto(key);
    const codes = ['SKT', 'SHT', 'PAS', 'HND', 'DEF', 'PHY'];
    const stats = codes.map(k => card.stats[k]);
    Object.assign(ctx.state, {
      collection: card.collection === 'allstar' ? 'as_' + card.id.split(':')[1].split('_')[0].toLowerCase() : THEME[card.collection],
      firstName: card.first_name, lastName: card.last_name,
      league: card.league, position: card.position, number: card.number ?? '',
      club: card.club.replaceAll('_', ' '), baseOvr: card.base_ovr, stats: [...stats],
      goalieStats: [...stats], accent: card.collection === 'cap_hit' ? '#f3c95d' : '#0b0b0c',
      zoom: card.collection === 'allstar' ? 74 : 100, offsetX: 0, offsetY: 0, level: 0, photo: photo ? await loadImage(photo) : null,
      statCodes: codes,
    });
    const maker = JSON.stringify(card.maker || 'CREATED BY PLAYER');
    vm.runInContext(
      `MAKER=${maker};collections.nhlmake.issue=MAKER;collections.nhlmake.eyebrow='FACEOFF MAKE · '+MAKER;`,
      ctx,
    );
    for (let level = 0; level <= 5; level++) {
      const canvas = createCanvas(900, 1260);
      ctx.drawCard(canvas, level);
      fs.writeFileSync(path.join(out, `${card.id.replace(':', '__')}__L${level}.png`), await canvas.encode('png'));
    }
    console.log('rendered', card.id, photo ? '' : '(placeholder)');
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
