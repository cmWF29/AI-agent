import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';

const [workspaceDir, skill, pythonExecutable] = process.argv.slice(2);
const receipt = console.log;
console.log = console.error;
const work = path.join(workspaceDir, 'work');
const modules = await fs.realpath(path.join(work, 'node_modules'));
process.env.RUNTIME_NODE_MODULES = modules;
const load = file => import(pathToFileURL(file).href);
const { Presentation, PresentationFile } = await load(path.join(modules, '@oai/artifact-tool/dist/artifact_tool.mjs'));
const helper = name => path.join(skill, 'container_tools', name);
const { resolvePresentationFont, makeSpeakerNotesParagraphs, finalizePresentation } =
    await load(helper('artifact_tool_utils.mjs'));
const { defineLayoutSlot, fillLayoutSlot, addSlideNumber } = await load(helper('native_layout_slots.mjs'));
let input = '';
process.stdin.setEncoding('utf8');
for await (const chunk of process.stdin) input += chunk;
const data = JSON.parse(input);
if (!/^[a-f0-9]{64}$/.test(data.input_sha256)) throw Error('Expected an input digest');
const id = data.input_sha256.slice(0, 16);
const stage = await fs.mkdtemp(path.join(work, 'render-'));
await fs.writeFile(path.join(stage, 'input.json'), input);
const candidatePath = path.join(stage, 'draft.pptx');
const finalPath = path.join(workspaceDir, 'output', 'Hive-' + id + '.pptx');
await fs.mkdir(path.dirname(finalPath), {recursive:true});
const W = 1440, H = 810;
const pres = Presentation.create({slideSize:{width:W,height:H}});
const face = resolvePresentationFont({fontFamily:'Arial'});
const position = (left,top,width,height) => ({left,top,width,height});
const style = (pt,color,bold=false) => ({
    typeface:face,fontSize:pt+'pt',bold,color,alignment:'left',
    verticalAlignment:'top',insets:0,autoFit:'none',wrap:'square',
});
const ink='#08383D', paper='#FAF7EF', gold='#F5C15C', rust='#A14319';
const templates = new Map();
function buildLayout(mode) {
    if (templates.has(mode)) return templates.get(mode);
    const dark = mode==='cover' || mode==='section';
    const primary=dark ? paper : ink, accent=dark ? gold : rust;
    const master=pres.masters.add(mode+' master');
    const layout=pres.layouts.add(mode);
    layout.setParentLayoutId(master.id);
    const slots={};
    function slot(key,name,type,box,format) {
        slots[key]=defineLayoutSlot(layout,{name,type,index:Object.keys(slots).length,position:box,style:format});
    }
    if(mode==='cover') {
        slot('title','Title','title',position(72,245,560,155),style(90,paper,true));
        slot('subtitle','Subtitle','subtitle',position(78,410,545,280),style(29,gold));
    } else {
        addSlideNumber(master,{position:position(1265,53,95,52),style:{...style(17,accent,true),alignment:'right'}});
        slot('section','Section','body',position(80,53,1100,52),style(17,accent,true));
        if (mode==='split') {
            slot('title','Title','title',position(78,170,540,510),style(41,ink,true));
            slot('lead','Subtitle','subtitle',position(664,175,696,255),style(26,rust,true));
            slot('detail','Example','body',position(664,453,696,307),style(21,ink));
        } else {
            slot('title','Title','title',position(78,145,1284,172),style(dark?48:42,primary,true));
            slot('lead','Subtitle','subtitle',position(80,344,1240,190),style(32,accent));
            slot('detail','Example','body',position(80,558,1180,215),style(22,primary));
        }
    }
    const item={layout,slots,fill:dark?ink:paper};
    templates.set(mode,item);
    return item;
}
function page(mode, row) {
    const {layout,slots,fill}=buildLayout(mode);
    const slide=pres.slides.add({layoutId:layout.id});
    slide.background.fill=fill;
    for (const [key,slot] of Object.entries(slots)) fillLayoutSlot(slide,slot,['title','lead','subtitle'].includes(key)?row[key].replace(/[.]+$/, ''):row[key]);
    slide.speakerNotes.text=makeSpeakerNotesParagraphs({cues:[row.note],sources:[row.citation]});
    return slide;
}
const cover=page('cover',{...data,note:data.subtitle,citation:data.slides[0].citation});
const photo = await fs.readFile(path.join(work,'cover.png')).catch(() => null);
if (photo) cover.images.add({blob:photo,contentType:'image/png',fit:'cover',
    alt:'A bee on a honeycomb archive drawer',position:position(640,0,800,H)});
for (const [i,row] of data.slides.entries()) {
    const first=row.section!==data.slides[i-1]?.section;
    const compact=row.title.length<39 && row.lead.length<108 && row.detail.length<210;
    page(first || i===data.slides.length-1 ? 'section' : i%2 && compact ? 'split' : 'body',row);
}
await (await PresentationFile.exportPptx(pres)).save(candidatePath);
for (const [i,slide] of pres.slides.items.entries()) {
    for (const format of ['png','layout']) {
        const blob=await pres.export({slide,format,scale:1});
        await fs.writeFile(path.join(stage,String(i+1)+'.'+format),new Uint8Array(await blob.arrayBuffer()));
    }
}
await finalizePresentation({
    workspaceDir,candidatePath,finalPath,pythonExecutable,
    requestedContentSlideCount:data.slides.length,
    integrityValidatorPath:helper('inspect_presentation_package_integrity.py'),
    layoutValidatorPath:helper('inspect_presentation_layout_geometry.py'),
    layoutArgs:['--expected-slide-size-emu',[W*9525,H*9525].join(','),'--validate-bullet-geometry'],
    requiredNativeTableOwnerSlides:[],requiredNativeChartOwnerSlides:[],
    fontPolicy:{basis:'design',families:[face]},verifyArtifactToolImport:true,
    receiptPath:path.join(stage,'validation.json'),
});
const sha256=createHash('sha256').update(await fs.readFile(finalPath)).digest('hex');
receipt(JSON.stringify({ok:true,count:data.slides.length,slides:pres.slides.items.length,
    path:finalPath,sha256,input_sha256:data.input_sha256}));
