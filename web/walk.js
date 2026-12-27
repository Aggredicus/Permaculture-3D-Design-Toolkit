// Metric terrain surface, draped with the same georeferenced plan used in 2D.
const clamp = (x, min, max) => Math.max(min, Math.min(x, max))
export function height(z, x, y) {
  x = clamp(x, 0, z[0].length - 1)
  y = clamp(y, 0, z.length - 1)
  const i = Math.min(z.length-2, Math.floor(y)), j = Math.min(z[0].length-2, Math.floor(x))
  const a = x-j, b = y-i
  // Interpolate on the same diagonal used by the mesh.
  return a+b <= 1 ? z[i][j]*(1-a-b) + z[i][j+1]*a + z[i+1][j]*b :
    z[i+1][j+1]*(a+b-1) + z[i+1][j]*(1-a) + z[i][j+1]*(1-b)
}

export function walker(canvas, result, texture) {
  const gl = canvas.getContext('webgl', {antialias:true})
  if (!gl) throw Error('WebGL unavailable. The overhead plan is still usable.')
  const program = gl.createProgram()
  function shader(type, source) {
    const s = gl.createShader(type)
    gl.shaderSource(s, source)
    gl.compileShader(s)
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw Error('Shader compilation failed')
    gl.attachShader(program, s)
    gl.deleteShader(s)
  }
  shader(gl.VERTEX_SHADER, `
    attribute vec3 pos;
    attribute vec2 uv;
    varying vec2 coord;
    uniform vec3 eye;
    uniform vec3 forward;
    uniform vec3 right;
    uniform float ratio;
    uniform float farClip;
    void main(){
      vec3 p = pos-eye;
      vec3 up = cross(right, forward);
      float d = dot(p, forward);
      float nearClip = 0.05;
      gl_Position = vec4(dot(p,right)*1.45/ratio, dot(p,up)*1.45,
        ((farClip+nearClip)*d-2.*farClip*nearClip)/(farClip-nearClip),d);
      coord = uv;
    }`)
  shader(gl.FRAGMENT_SHADER, `
    precision mediump float;
    varying vec2 coord;
    uniform sampler2D plan;
    void main(){gl_FragColor=texture2D(plan,coord);}`)
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error('WebGL initialization failed')
  gl.useProgram(program)
  const z = result.z, s = result.grid.step, w = z[0].length-1, h = z.length-1
  const xyzuv = []
  function point(i,j) { xyzuv.push(j*s, z[i][j]-z[0][0], i*s, j/w, i/h) }
  for (let i=0;i<h;i++) for(let j=0;j<w;j++){
    point(i,j); point(i+1,j); point(i,j+1)
    point(i,j+1); point(i+1,j); point(i+1,j+1)
  }
  const buffer = gl.createBuffer(), tex = gl.createTexture()
  gl.bindBuffer(gl.ARRAY_BUFFER,buffer)
  gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(xyzuv),gl.STATIC_DRAW)
  for (const [name, count, offset] of [['pos',3,0],['uv',2,12]]) {
    const loc = gl.getAttribLocation(program, name)
    gl.enableVertexAttribArray(loc)
    gl.vertexAttribPointer(loc, count, gl.FLOAT, false, 20, offset)
  }
  gl.bindTexture(gl.TEXTURE_2D,tex)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
  gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR)
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,texture)
  gl.enable(gl.DEPTH_TEST)
  let x=w*.36, y=h*.83, yaw=0, pitch=-.19
  const loc = name => gl.getUniformLocation(program,name)
  function draw(step=0, turn=0, tilt=0) {
    yaw += turn
    pitch = clamp(pitch+tilt,-1.45,1.2)
    const c=Math.cos(yaw), t=Math.sin(yaw), a=Math.cos(pitch)
    x = clamp(x+step*t/s,0,w)
    y = clamp(y-step*c/s,0,h)
    canvas.width = Math.max(1,canvas.clientWidth*1.5)
    canvas.height = Math.max(1,canvas.clientHeight*1.5)
    gl.viewport(0,0,canvas.width,canvas.height)
    gl.clearColor(.78,.87,.90,1)
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
    gl.uniform3f(loc('eye'),x*s,height(z,x,y)-z[0][0]+1.65,y*s)
    gl.uniform3f(loc('forward'),a*t,Math.sin(pitch),-a*c)
    gl.uniform3f(loc('right'),c,0,t)
    gl.uniform1f(loc('ratio'),canvas.width/canvas.height)
    gl.uniform1f(loc('farClip'),Math.hypot(w,h)*s+30000)
    gl.drawArrays(gl.TRIANGLES,0,xyzuv.length/5)
  }
  draw()
  return {draw, dispose(){gl.deleteTexture(tex);gl.deleteBuffer(buffer);gl.deleteProgram(program)}}
}
