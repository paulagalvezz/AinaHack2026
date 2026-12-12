import {
  AmbientLight, DirectionalLight, Mesh, MeshLambertMaterial,
  OctahedronGeometry, OrthographicCamera, Scene,
} from "three";
import { SVGRenderer } from "three/addons/renderers/SVGRenderer.js";

// Render the travelling packets as faceted 3D crystals. SVGRenderer keeps the
// circuit and the scene aligned, including on devices without WebGL.
export function createPackets(host: HTMLElement, paths: SVGPathElement[], width: number, height: number) {
  const renderer = new SVGRenderer();
  renderer.setSize(width, height);
  renderer.setPrecision(2);
  const scene = new Scene();
  const camera = new OrthographicCamera(0, width, height, 0, 1, 200);
  camera.position.z = 100;
  const light = new DirectionalLight(0xffffff, 3.2);
  light.position.set(-3, 5, 6);
  scene.add(light, new AmbientLight(0xffffff, 1.6));
  host.append(renderer.domElement);
  const geometry = new OctahedronGeometry(1);
  const streams = paths.map(path => {
    const material = new MeshLambertMaterial({ color: path.dataset.color });
    const tail = Array.from({ length: 6 }, (_, index) => {
      const mesh = new Mesh(geometry, material);
      mesh.scale.setScalar(index ? 4 - index * .55 : 8);
      scene.add(mesh);
      return mesh;
    });
    const length = path.getTotalLength();
    // Horizontal connectors extend underneath the platforms. Start at the
    // visible edge, and keep the trail proportional on short vertical links.
    const inset = path.dataset.vertical === "true" ? 0 : Math.min(54, length * .31);
    const visible = length - 2 * inset;
    return { path, material, tail, inset, visible, spacing: Math.min(7, visible / 9) };
  });

  return {
    draw(progress: number) {
      for (const { path, inset, visible, spacing, tail } of streams) {
        tail.forEach((mesh, i) => {
          const distance = progress * (visible + spacing * 5) - i * spacing;
          mesh.visible = distance >= 0 && distance <= visible;
          if (!mesh.visible) return;
          const point = path.getPointAtLength(inset + distance);
          mesh.position.set(point.x, height - point.y, 0);
          mesh.rotation.set(progress * 7, progress * 10, progress * 5);
        });
      }
      renderer.render(scene, camera);
      renderer.domElement.style.backgroundColor = "transparent";
    },
    dispose() {
      renderer.domElement.remove();
      geometry.dispose();
      streams.forEach(({ material }) => material.dispose());
    },
  };
}
