#version 330 core

layout(location = 0) in vec2 in_pos;

uniform vec2 u_light_pos;
uniform float u_light_radius;
uniform vec2 u_camera_origin;
uniform vec2 u_logical_size;

out vec2 v_world_pos;

/* Projeta apenas o quadrado envolvente da luz (evita fragmentos fora do raio). */
void main() {
    vec2 world_pos = u_light_pos + in_pos * u_light_radius;
    vec2 cam_uv = (world_pos - u_camera_origin) / u_logical_size;
    vec2 ndc = vec2(cam_uv.x * 2.0 - 1.0, 1.0 - cam_uv.y * 2.0);
    v_world_pos = world_pos;
    gl_Position = vec4(ndc, 0.0, 1.0);
}
