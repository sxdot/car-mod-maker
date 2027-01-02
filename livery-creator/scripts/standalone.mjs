import fs from 'node:fs';
import path from 'node:path';
let html=fs.readFileSync('dist/index.html','utf8');
html=html.replace(/<script type="module" crossorigin src="([^"]+)"><\/script>/g,(_,p)=>'<script type="module">'+fs.readFileSync(path.join('dist',p),'utf8').replace(/<\/script/gi,'<\\/script')+'</script>');
html=html.replace(/<link rel="stylesheet" crossorigin href="([^"]+)">/g,(_,p)=>'<style>'+fs.readFileSync(path.join('dist',p),'utf8')+'</style>');
fs.writeFileSync('dist/R-Spec-Livery-Creator-V0.2.html',html);
