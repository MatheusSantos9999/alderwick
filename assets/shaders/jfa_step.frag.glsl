#version 330 core

in vec2 v_uv;
out vec4 frag_seed;

uniform sampler2D u_seed_tex;
uniform vec2 u_step_uv;

/* Estagio iterativo do Jump Flooding Algorithm (Rong & Tan, ACM I3D 2006):
 * Testa os 9 vizinhos separados por u_step_uv (N/2, N/4, ..., 1) e guarda a semente mais proxima.
 */
void main() {
    vec2 best_seed = vec2(-1.0);
    float best_d2 = 1e9;

    for (int dy = -1; dy <= 1; ++dy) {
        for (int dx = -1; dx <= 1; ++dx) {
            vec2 sample_uv = clamp(v_uv + vec2(float(dx), float(dy)) * u_step_uv, vec2(0.0), vec2(1.0));
            vec2 candidate = texture(u_seed_tex, sample_uv).xy;
            if (candidate.x >= 0.0) {
                vec2 diff = candidate - v_uv;
                float d2 = dot(diff, diff);
                if (d2 < best_d2) {
                    best_d2 = d2;
                    best_seed = candidate;
                }
            }
        }
    }

    frag_seed = vec4(best_seed, 0.0, 1.0);
}
