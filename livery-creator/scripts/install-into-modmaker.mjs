// Build first with npm run build. Install only the three editor assets.
import fs from 'node:fs';import path from 'node:path';
const web='../carmaker/web';let html=fs.readFileSync('dist/index.html','utf8');
for(const ext of ['js','css']){
 const m=html.match(new RegExp('./assets/[^" ]+\\.'+ext));if(!m)throw Error('Missing '+ext);
 const dst='livery.'+ext;fs.copyFileSync(path.join('dist',m[0]),path.join(web,dst));html=html.replace(m[0],dst);
}
fs.writeFileSync(path.join(web,'livery.html'),html);
