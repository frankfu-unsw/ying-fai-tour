"""Pack the KayKit Furniture Bits models the tour uses into one GLB, recoloured to the flat's palette.

KayKit : Furniture Bits 1.0 by Kay Lousberg (www.kaylousberg.com), CC0 1.0 -- free for any use, credit not required.
Source: https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0 (addons/kaykit_furniture_bits/Assets/gltf)

Every model shares one 1024 px colour atlas of gradient bands. The bands the tour uses are re-tinted (keeping each
band's shading) so the toy-bright yellows and blues become the oak, grey-green fabric and linen of the drawn flats;
the rug gets its own copy with the yellow band turned to the rug's beige.

  python3 kaykit_pack.py <KayKit gltf folder> <out.glb | out.json>

A .json name writes the glTF as JSON with its data embedded (base64), which hosts that won't serve .glb still serve.
"""
import io, json, struct, sys
from PIL import Image

MODELS = ['couch_pillows', 'bed_double_A', 'bed_single_A', 'chair_A', 'cabinet_medium', 'table_medium', 'rug_rectangle_A']
RUGS = {'rug_rectangle_A'}
# atlas bands (x0, y0, x1, y1 in the 1024 px atlas) and the colour each becomes
TINT = [
    ((0, 0, 384, 256), 0xb48a5e),      # darker wood
    ((384, 0, 640, 256), 0xc49a6c),    # wood: the flats' oak
    ((640, 0, 768, 256), 0xd8bb92),    # pale wood
    ((512, 512, 640, 768), 0xd8bb92),  # pale wood
    ((640, 512, 768, 768), 0xa87e54),  # dark wood
    ((0, 256, 256, 512), 0x7f8b86),    # upholstery (yellow): the sofa's grey-green fabric
    ((256, 256, 512, 512), 0x7d8fa3),  # covers and cushions (blue): a dusty blue
]
RUG_TINT = [((0, 256, 256, 512), 0xd8cdbb)]


def tint(img, bands):
    img = img.copy(); px = img.load()
    for (x0, y0, x1, y1), hexc in bands:
        lum = lambda c: .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
        mean = sum(lum(px[x, y]) for x in range(x0, x1, 4) for y in range(y0, y1, 4)) / (((x1 - x0) // 4) * ((y1 - y0) // 4))
        t = [(hexc >> 16) & 255, (hexc >> 8) & 255, hexc & 255]
        for x in range(x0, x1):
            for y in range(y0, y1):
                k = lum(px[x, y]) / mean
                px[x, y] = tuple(max(0, min(255, round(c * k))) for c in t)
    out = io.BytesIO(); img.resize((512, 512), Image.LANCZOS).save(out, 'PNG'); return out.getvalue()


def main(src, dst):
    atlas = Image.open(f'{src}/furniturebits_texture.png').convert('RGB')
    imgs = [tint(atlas, TINT), tint(atlas, TINT + RUG_TINT)]
    blob = bytearray(); views = []; accs = []; meshes = []; nodes = []

    def add_view(data, target=None):
        while len(blob) % 4: blob.append(0)
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(data), **({'target': target} if target else {})})
        blob.extend(data); return len(views) - 1

    for name in MODELS:
        j = json.load(open(f'{src}/{name}.gltf')); b = open(f'{src}/{name}.bin', 'rb').read()
        prims = []
        for p in j['meshes'][0]['primitives']:
            def copy(ai, target):
                a = dict(j['accessors'][ai]); v = j['bufferViews'][a['bufferView']]
                size = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']] * {5126: 4, 5123: 2, 5125: 4}[a['componentType']]
                off = v.get('byteOffset', 0) + a.pop('byteOffset', 0)
                assert v.get('byteStride', size) == size
                a['bufferView'] = add_view(b[off:off + size * a['count']], target); accs.append(a); return len(accs) - 1
            prims.append({'attributes': {k: copy(i, 34962) for k, i in p['attributes'].items()},
                          'indices': copy(p['indices'], 34963), 'material': 1 if name in RUGS else 0})
        meshes.append({'name': name, 'primitives': prims}); nodes.append({'name': name, 'mesh': len(meshes) - 1})
    images = [{'bufferView': add_view(d), 'mimeType': 'image/png'} for d in imgs]
    while len(blob) % 4: blob.append(0)
    gl = {'asset': {'version': '2.0', 'generator': 'ying-fai-tour kaykit_pack.py',
                    'copyright': 'KayKit Furniture Bits by Kay Lousberg (kaylousberg.com), CC0 1.0; recoloured'},
          'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}], 'nodes': nodes, 'meshes': meshes,
          'materials': [{'name': n, 'pbrMetallicRoughness': {'baseColorTexture': {'index': i}, 'metallicFactor': 0, 'roughnessFactor': .7}}
                        for i, n in enumerate(['kaykit', 'kaykit_rug'])],
          'textures': [{'sampler': 0, 'source': 0}, {'sampler': 0, 'source': 1}],
          'samplers': [{'magFilter': 9729, 'minFilter': 9987}], 'images': images,
          'accessors': accs, 'bufferViews': views, 'buffers': [{'byteLength': len(blob)}]}
    if not dst.endswith('.glb'):
        import base64
        gl['buffers'][0]['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(bytes(blob)).decode()
        open(dst, 'w').write(json.dumps(gl, separators=(',', ':'))); return
    js = json.dumps(gl, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    with open(dst, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(blob), 0x004E4942)); f.write(blob)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
