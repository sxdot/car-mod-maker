#!/usr/bin/env python3
"""Read-only non-JavaScript reference consumer. Optional dependency: jsonschema."""
import argparse, hashlib, json
from pathlib import Path
import jsonschema

def inspect(project, source, mesh_count, material_count):
    schema=json.loads((Path(__file__).resolve().parents[1]/'contracts/project-v2.schema.json').read_text())
    data=json.loads(Path(project).read_text(), parse_constant=lambda x: (_ for _ in ()).throw(ValueError(f'Invalid JSON number: {x}')))
    if data.get('format')=='rspec-livery-project' and data.get('version')==1:
        data={**data,'version':2,'layers':data.get('layers',[])}
    jsonschema.Draft202012Validator(schema).validate(data)
    if hashlib.sha256(Path(source).read_bytes()).hexdigest()!=data['source']['sha256']:
        raise ValueError('Source GLB SHA-256 differs')
    if any(int(k)>=material_count for k in data['colors']):
        raise ValueError('Material index out of bounds')
    if any(layer['mesh']>=mesh_count for layer in data['layers']):
        raise ValueError('Mesh index out of bounds')
    return {'format':data['format'],'version':data['version'],'source_sha256':data['source']['sha256'],
            'paint_materials':len(data['colors']),'layers':len(data['layers']),
            'visible_layers':sum(layer['visible'] for layer in data['layers'])}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('project');p.add_argument('source')
    p.add_argument('--meshes',type=int,required=True,help='Original editor traversal count')
    p.add_argument('--materials',type=int,required=True,help='Original GLB material count')
    args=p.parse_args()
    print(json.dumps(inspect(args.project,args.source,args.meshes,args.materials),indent=2))
