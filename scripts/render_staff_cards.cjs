// Draw cards with the Card Studio page in Chromium: the FACEOFF team cards (template «Staff ·
// Seraph», the default) and any other studio template named by the job's «collection».
//   node scripts/render_staff_cards.cjs <jobs.json> <out dir>
// Called by scripts/build_staff_cards.py; output: <id>__L<level>.png for levels 0..5.
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');

const [jobsFile, out] = process.argv.slice(2);
const page = 'file://' + path.resolve(__dirname, '../card-studio/dist/index.html');

(async () => {
  const jobs = JSON.parse(fs.readFileSync(jobsFile, 'utf8'));
  fs.mkdirSync(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CARD_STUDIO_CHROME || undefined});
  const tab = await browser.newPage();
  const errors = [];
  tab.on('pageerror', e => errors.push(e.message));
  await tab.goto(page);
  await tab.evaluate(() => document.fonts.ready);
  await tab.evaluate(() => makeArtReady);
  await tab.evaluate(() => clanArtReady);
  for (const job of jobs) {
    const photo = job.photo ? 'data:image/png;base64,' + fs.readFileSync(job.photo).toString('base64') : null;
    const levels = await tab.evaluate(async ({job, photo}) => {
      let image = null;
      if (photo) { image = new Image(); image.src = photo; await image.decode(); }
      Object.assign(state, {
        collection: job.collection || 'staff1', firstName: job.firstName, lastName: job.lastName, league: job.league,
        position: job.position, number: job.number, club: job.club, baseOvr: job.ovr,
        stats: [...job.stats], goalieStats: [...job.stats], accent: job.accent, editionLabel: job.role,
        zoom: 100, offsetX: 0, offsetY: 0, level: 0, photo: image,
        exclusive: !!job.exclusive, exclusiveStyle: job.exclusiveStyle || 'fire', // fire of the exclusives (fire.js)
        statCodes: ['SKT', 'SHT', 'PAS', 'HND', 'DEF', 'PHY'],
      });
      const canvas = document.createElement('canvas');
      const result = [];
      for (let level = 0; level <= 5; level++) { drawCard(canvas, level); result.push(canvas.toDataURL('image/png')); }
      return result;
    }, {job, photo});
    levels.forEach((data, level) => fs.writeFileSync(
      path.join(out, `${job.id.replace(':', '__')}__L${level}.png`), Buffer.from(data.split(',')[1], 'base64')));
    console.log('rendered', job.id, job.photo ? '' : '(placeholder)');
  }
  await browser.close();
  if (errors.length) { console.error(errors); process.exitCode = 1; }
})().catch(e => { console.error(e); process.exitCode = 1; });
