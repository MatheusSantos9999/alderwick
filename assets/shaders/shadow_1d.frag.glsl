#version 330 core

in vec2 v_uv;
out vec4 frag_dist;

uniform sampler2D u_occluder_tex;
uniform vec2 u_occluder_origin;
uniform vec2 u_occluder_size;
uniform vec2 u_light_pos;
uniform float u_light_radius;

#ifndef SHADOW_RAY_STEPS
#define SHADOW_RAY_STEPS 128
#endif

const float PI = 3.14159265359;
const float TWO_PI = 6.28318530718;

/* Preenche uma linha do shadow map 1D (distancia normalizada [0, 1] ao 1o oclusor).
 * Suporta mundos abertos maiores que a tela via janela (u_occluder_origin, u_occluder_size).
 * Executado apenas para luzes sujas (dirty flag); luzes estaticas cacheadas = 0 leituras.
 */
void main() {
    float theta = v_uv.x * TWO_PI - PI;
    vec2 ray_dir = vec2(cos(theta), sin(theta));
    float min_dist = 1.0;

    for (int i = 1; i <= SHADOW_RAY_STEPS; ++i) {
        float t = float(i) / float(SHADOW_RAY_STEPS);
        vec2 sample_world = u_light_pos + ray_dir * (t * u_light_radius);
        vec2 occ_uv = vec2(
            (sample_world.x - u_occluder_origin.x) / u_occluder_size.x,
            1.0 - (sample_world.y - u_occluder_origin.y) / u_occluder_size.y
        );
        bool in_bounds = (
            occ_uv.x >= 0.0 && occ_uv.x <= 1.0
            && occ_uv.y >= 0.0 && occ_uv.y <= 1.0
        );
        if (in_bounds && texture(u_occluder_tex, occ_uv).r > 0.5) {
            min_dist = t;
            break;
        }
    }

    frag_dist = vec4(min_dist, 0.0, 0.0, 1.0);
}
