import { dimensions } from './presets.js';

const vertex = `#version 300 es
in vec2 position;
out vec2 uv;
void main() { uv = position * .5 + .5; gl_Position = vec4(position, 0., 1.); }
`;
const fragment = `#version 300 es
precision highp float;
uniform sampler2D image;
uniform vec2 sourceSize, outputSize;
uniform float intensity, brightness, contrast, saturation, temperature, tint, exposure, blacks;
uniform float blur, bloom, noise, vignette, aberration, distortion, colorBits, clock, mode, split, framing;
in vec2 uv;
out vec4 result;
float random(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + floor(clock)*.73)*43758.5453); }
vec3 sampleImage(vec2 p) { return texture(image, clamp(p, 0., 1.)).rgb; }
void main() {
  vec2 p = uv;
  float sourceAspect = sourceSize.x / sourceSize.y;
  float targetAspect = outputSize.x / outputSize.y;
  vec2 factor = vec2(targetAspect / sourceAspect, 1.);
  if (framing < .5) factor /= max(factor.x, 1.);
  else if (framing < 1.5) factor /= min(factor.x, 1.);
  else factor = vec2(1.);
  p = (p - .5) * factor + .5;
  if (any(lessThan(p, vec2(0.))) || any(greaterThan(p, vec2(1.)))) { result = vec4(0.,0.,0.,1.); return; }
  vec3 original = sampleImage(p);
  vec2 centered = p - .5;
  p = .5 + centered * (1. + distortion * intensity * dot(centered, centered) * 3.);
  vec2 pixel = 1. / outputSize;
  vec2 offset = pixel * blur * intensity * 1.5;
  vec3 color = sampleImage(p) * .28;
  vec3 glow = vec3(0.);
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++) {
    vec2 direction = vec2(float(x), float(y));
    color += sampleImage(p + direction * offset) * .08;
    glow += max(sampleImage(p + direction * pixel * 6.) - .65, 0.) / 9.;
  }
  float shift = aberration * intensity * pixel.x * 3.;
  color.r += sampleImage(p + vec2(shift,0.)).r - sampleImage(p).r;
  color.b += sampleImage(p - vec2(shift,0.)).b - sampleImage(p).b;
  color *= exp2(exposure * intensity);
  color = (color - .5) * mix(1., contrast, intensity) + .5 + brightness * intensity;
  float luma = dot(color, vec3(.299,.587,.114));
  color = mix(vec3(luma), color, mix(1., saturation, intensity));
  color += vec3(temperature*.09 + tint*.025, -tint*.05, -temperature*.09 + tint*.025) * intensity;
  color = color * (1. - blacks * intensity) + blacks * intensity;
  color += glow * bloom * intensity * 2.;
  color *= 1. - vignette * intensity * smoothstep(.15, .72, length(uv-.5));
  float grain = random(floor(uv*outputSize));
  color += (grain-.5) * noise * intensity;
  float steps = exp2(floor(mix(8., colorBits, intensity)+.5)) - 1.;
  color = floor(clamp(color,0.,1.) * steps + .5) / steps;
  if (mode > .5 && mode < 1.5) color = original;
  if (mode > 1.5) {
    if (uv.x < split) color = original;
    if (abs(uv.x-split) < 1./outputSize.x) color = vec3(.98,.96,.9);
  }
  result = vec4(clamp(color,0.,1.),1.);
}`;

export class Renderer {
  constructor(canvas, onLost) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext('webgl2', { alpha: false, antialias: false, preserveDrawingBuffer: true });
    if (!gl) throw new Error('GPU effects need WebGL2. Enable graphics acceleration in your browser, then reload.');
    canvas.addEventListener('webglcontextlost', event => { event.preventDefault(); this.lost = true; onLost(); });
    canvas.addEventListener('webglcontextrestored', () => location.reload());
    const shaders = [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]].map(([type, code]) => {
      const shader = gl.createShader(type); gl.shaderSource(shader, code); gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(`GPU shader failed: ${gl.getShaderInfoLog(shader)}`);
      return shader;
    });
    this.program = gl.createProgram();
    shaders.forEach(shader => gl.attachShader(this.program, shader)); gl.linkProgram(this.program);
    if (!gl.getProgramParameter(this.program, gl.LINK_STATUS)) throw new Error('Could not initialize the GPU effects.');
    gl.useProgram(this.program);
    const buffer = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(this.program, 'position');
    gl.enableVertexAttribArray(position); gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.uniform1i(gl.getUniformLocation(this.program, 'image'), 0);
    this.uniforms = Object.fromEntries(['sourceSize','outputSize', 'clock','mode','split','framing', 'intensity','brightness','contrast','saturation','temperature','tint','exposure','blacks','blur','bloom','noise','vignette','aberration','distortion','colorBits'].map(name => [name, gl.getUniformLocation(this.program, name)]));
    const debug = gl.getExtension('WEBGL_debug_renderer_info');
    this.device = debug ? gl.getParameter(debug.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
  }
  draw(source, p, { mode = 0, split = .5, time = 0 } = {}) {
    if (this.lost) return;
    const gl = this.gl;
    const sw = source.videoWidth || source.naturalWidth || source.width, sh = source.videoHeight || source.naturalHeight || source.height;
    if (!sw || !sh) return;
    const [width, height] = dimensions(p, sw, sh);
    if (this.canvas.width !== width || this.canvas.height !== height) { this.canvas.width = width; this.canvas.height = height; }
    gl.viewport(0, 0, width, height);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    gl.uniform2f(this.uniforms.sourceSize, sw, sh); gl.uniform2f(this.uniforms.outputSize, width, height);
    for (const key of Object.keys(this.uniforms)) if (typeof p[key] === 'number') gl.uniform1f(this.uniforms[key], p[key]);
    gl.uniform1f(this.uniforms.framing, ['crop', 'fit', 'stretch'].indexOf(p.framing));
    gl.uniform1f(this.uniforms.clock, Math.floor(time * p.fps)); gl.uniform1f(this.uniforms.mode, mode); gl.uniform1f(this.uniforms.split, split);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
  }
}
