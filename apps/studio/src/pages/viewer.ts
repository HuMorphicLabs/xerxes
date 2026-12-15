import * as T from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import rig from "./rig.json";
import { degrees, jointName } from "./rig";
import type { Preview } from "./RobotView";

export type Viewer = ReturnType<typeof createViewer>;
export function createViewer(
  canvas: HTMLCanvasElement,
  data: ArrayBuffer,
  hover: (name: string) => void,
) {
  const renderer = new T.WebGLRenderer({
    canvas,
    alpha: true,
    antialias: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.01, 10);
  camera.up.set(0, 0, 1);
  camera.position.set(1.25, -0.34, 0.17);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 0, -0.015);
  controls.enablePan = false;
  controls.minZoom = 0.55;
  controls.maxZoom = 5;
  controls.update();
  controls.saveState();
  const root = new T.Group(),
    head = new T.Group();
  const nodes: Record<string, T.Group> = { pelvis: root, head };
  scene.add(root, new T.HemisphereLight(0xffffff, 0xb3bed4, 1.65));
  for (const [x, y, z, k] of [
    [2, -2, 3, 2.1],
    [-1, 2, 1, 1.8],
  ] as const) {
    const light = new T.DirectionalLight(0xffffff, k);
    light.position.set(x, y, z);
    scene.add(light);
  }
  const hinges = rig.links.map(({ parent, name, pivot, axis }) => {
    const node = new T.Group();
    nodes[name] = node;
    nodes[parent]!.add(node);
    node.position.fromArray(pivot);
    return { name, node, axis: new T.Vector3().fromArray(axis) };
  });
  nodes.c_wst_yaw!.add(head);
  head.position.z = 0.153;
  const surfaces = rig.parts.map(
    ({ name, offset, vertices, indices, light }) => {
      const geometry = new T.BufferGeometry();
      geometry.setAttribute(
        "position",
        new T.BufferAttribute(new Float32Array(data, offset, vertices * 3), 3),
      );
      geometry.setIndex(
        new T.BufferAttribute(
          new Uint16Array(data, offset + vertices * 12, indices),
          1,
        ),
      );
      const material = new T.MeshStandardMaterial({
        color: light ? 0xd4d9e4 : 0x363b45,
        flatShading: true,
        side: T.DoubleSide,
        roughness: 0.6,
      });
      const mesh = new T.Mesh(geometry, material);
      mesh.name = name;
      nodes[name]!.add(mesh);
      if (name === "head") mesh.position.z = -0.153;
      return mesh;
    },
  );
  const pins = hinges.map(({ node, name }) => {
    const pin = document.createElement("button");
    pin.type = "button";
    pin.className = "joint-pin";
    pin.onclick = () => props.choose(jointName(name, props.webots));
    pin.onmouseenter = pin.onfocus = () =>
      highlight(jointName(name, props.webots));
    pin.onmouseleave = pin.onblur = leave;
    canvas.parentElement!.append(pin);
    return { node, name, pin };
  });
  const point = new T.Vector3();
  const bounds = new T.Box3();
  const box = new T.Box3();
  const matrix = new T.Matrix4();
  let aspect = 1;
  let props: Preview,
    over = "",
    show = true;
  function render() {
    if (!props) return;
    for (const m of surfaces) {
      const id = jointName(m.name, props.webots);
      m.material.emissive.setHex(
        id === props.selected ? 0x935500 : id === over ? 0x007e73 : 0,
      );
    }
    // Fit the projected link bounds, keeping user orbit and zoom independent.
    root.updateMatrixWorld();
    camera.updateMatrixWorld();
    bounds.makeEmpty();
    for (const mesh of surfaces) {
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      matrix.multiplyMatrices(camera.matrixWorldInverse, mesh.matrixWorld);
      bounds.union(box.copy(mesh.geometry.boundingBox!).applyMatrix4(matrix));
    }
    const half = Math.max(
      0.307,
      0.36 / aspect,
      1.07 * bounds.max.y,
      -1.07 * bounds.min.y,
      (1.07 * bounds.max.x) / aspect,
      (-1.07 * bounds.min.x) / aspect,
    );
    camera.top = half;
    camera.bottom = -half;
    camera.right = half * aspect;
    camera.left = -camera.right;
    camera.updateProjectionMatrix();
    for (const { node, pin, name } of pins) {
      const id = jointName(name, props.webots);
      point.setFromMatrixPosition(node.matrixWorld).project(camera);
      pin.hidden = !show || Math.abs(point.x) > 1 || Math.abs(point.y) > 1;
      if (pin.hidden) continue;
      pin.setAttribute("aria-label", "Select " + id.replaceAll("_", " "));
      pin.setAttribute("aria-pressed", String(id === props.selected));
      pin.style.left = 50 + 50 * point.x + "%";
      pin.style.top = 50 - 50 * point.y + "%";
    }
    renderer.render(scene, camera);
  }
  function resize() {
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    if (!w || !h) return;
    aspect = w / h;
    renderer.setSize(w, h, false);
    render();
  }
  const observer = new ResizeObserver(resize);
  observer.observe(canvas);
  resize();
  controls.addEventListener("change", render);
  const ray = new T.Raycaster(),
    pointer = new T.Vector2(),
    start = new T.Vector2();
  function hit(e: PointerEvent) {
    const rect = canvas.getBoundingClientRect();
    pointer.set(
      ((e.clientX - rect.left) * 2) / rect.width - 1,
      1 - ((e.clientY - rect.top) * 2) / rect.height,
    );
    ray.setFromCamera(pointer, camera);
    const obj = ray.intersectObjects(surfaces, false)[0]?.object;
    return obj ? jointName(obj.name, props.webots) : "";
  }
  function highlight(id: string) {
    if (id === over) return;
    over = id;
    hover(id);
    canvas.style.cursor = id ? "pointer" : "grab";
    render();
  }
  function down(e: PointerEvent) {
    start.set(e.clientX, e.clientY);
  }
  function move(e: PointerEvent) {
    if (!e.buttons && props) highlight(hit(e));
  }
  function leave() {
    highlight("");
  }
  function up(e: PointerEvent) {
    if (
      props &&
      e.button === 0 &&
      Math.hypot(start.x - e.clientX, start.y - e.clientY) < 5
    ) {
      const id = hit(e);
      if (id) props.choose(id);
    }
  }
  canvas.addEventListener("pointerdown", down);
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerleave", leave);
  canvas.addEventListener("pointerup", up);
  return {
    update(next: Preview, visible: boolean) {
      if (props?.webots !== next.webots) {
        over = "";
        hover("");
      }
      props = next;
      show = visible;
      const rad = Math.PI / 180;
      root.rotation.y = props.pitch * rad;
      for (const { node, axis, name } of hinges)
        node.quaternion.setFromAxisAngle(
          axis,
          degrees(name, props.pose, props.webots) * rad,
        );
      const p = props.webots ? {} : props.pose;
      head.rotation.set(
        (p.neck_roll ?? 0) * rad,
        (p.neck_pitch ?? 0) * rad,
        (p.neck_yaw ?? 0) * rad,
        "ZYX",
      );
      render();
    },
    reset() {
      controls.reset();
      render();
    },
    zoom(factor: number) {
      camera.zoom = T.MathUtils.clamp(camera.zoom * factor, 0.55, 5);
      camera.updateProjectionMatrix();
      render();
    },
    dispose() {
      observer.disconnect();
      controls.dispose();
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", move);
      canvas.removeEventListener("pointerleave", leave);
      canvas.removeEventListener("pointerup", up);
      for (const { pin } of pins) pin.remove();
      for (const obj of surfaces) {
        obj.geometry.dispose();
        obj.material.dispose();
      }
      renderer.dispose();
    },
  };
}
