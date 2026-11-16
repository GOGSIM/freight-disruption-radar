CREATE INDEX ix_road_edges_geography ON core.road_edges USING gist ((geom::geography));
