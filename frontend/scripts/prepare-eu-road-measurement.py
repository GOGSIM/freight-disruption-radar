import csv,gzip,hashlib,io,json,tarfile
from pathlib import Path
import argparse

parser = argparse.ArgumentParser(description='Recreate a road response from the pinned EU routing archive for a browser performance test.')
parser.add_argument('archive', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
archive = args.archive
with tarfile.open(archive) as t:
    index=json.load(t.extractfile('graph-files.json'))
    raw=t.extractfile('road_edges.csv').read()
    assert hashlib.sha256(raw).hexdigest()==index['sha256']['road_edges.csv']
    features=[{'type':'Feature', 'geometry':{'type':'LineString','coordinates':json.loads(r['geometry'])}, 'properties':{k:r[k] for k in ('edge_id','road_class','osm_way_id')}} for r in csv.DictReader(io.StringIO(raw.decode()))]
    assert len(features)==index['edge_count']==162787
    data=json.dumps({'type':'FeatureCollection','data_pack':'eu-nl-de-be-2024','graph_version':index['graph_version'],'features':features},separators=(',', ':')).encode()
path=args.output
path.parent.mkdir(parents=True, exist_ok=True)
path.write_bytes(data)
compressed=gzip.compress(data,compresslevel=6)
path.with_suffix('.json.gz').write_bytes(compressed)
print(len(features),len(data),len(compressed),hashlib.sha256(archive.read_bytes()).hexdigest())
