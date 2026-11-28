// Coordinates from data/sample/dev-mini/road_nodes.csv.
export const demoNodes = {
  "type": "FeatureCollection",
  "graph_version": "dev-mini-v1",
  "data_pack": "dev-mini",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "node_id": "1",
        "name": "Учебный терминал A"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.4,
          29.75
        ]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "node_id": "2",
        "name": "Учебный узел 2"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.38,
          29.75
        ]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "node_id": "3",
        "name": "Учебный узел 3"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.36,
          29.75
        ]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "node_id": "4",
        "name": "Учебный узел 4"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.38,
          29.77
        ]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "node_id": "5",
        "name": "Учебный узел 5"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.36,
          29.77
        ]
      }
    },
    {
      "type": "Feature",
      "properties": {
        "node_id": "6",
        "name": "Учебный терминал Б"
      },
      "geometry": {
        "type": "Point",
        "coordinates": [
          -95.34,
          29.75
        ]
      }
    }
  ]
};

export const demoExample = [demoNodes.features[0], demoNodes.features.at(-1)];
