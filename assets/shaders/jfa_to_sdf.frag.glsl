#version 330 core

in vec2 v_uv;
out vec4 frag_sdf;

uniform sampler2D u_seed_tex;
uniform sampler2D u_occ_tex;
uniform vec2 u_world_size;

/* Converte mapa de sementes JFA em campo de distancia 2D (SDF em pixels de mundo, R16F).
 * Valores positivos = distancia ao oclusor mais proximo; <= 0.0 = interior de oclusor.
 */
void main() {
    float solid = texture(u_occ_tex, v_uv).r;
    if (solid > 0.5) {
        frag_sdf = vec4(-8.0, 0.0, 0.0, 1.0);
        return;
    }
    vec2 seed = texture(u_seed_tex, v_uv).xy;
    float dist_px = 4096.0;
    if (seed.x >= 0.0) {
        dist_px = min(4096.0, length((v_uv - seed) * u_world_size));
    }
    frag_sdf = vec4(dist_px, 0.0, 0.0, 1.0);
}
