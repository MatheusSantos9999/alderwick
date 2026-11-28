#version 330 core

in vec2 v_uv;
out vec4 frag_seed;

uniform sampler2D u_occ_tex;

/* Estagio 1 do Jump Flooding Algorithm (Rong & Tan, ACM I3D 2006):
 * Marca pixels oclusores com sua propria coordenada UV e pixels livres com (-1, -1).
 */
void main() {
    float solid = texture(u_occ_tex, v_uv).r;
    if (solid > 0.5) {
        frag_seed = vec4(v_uv, 0.0, 1.0);
    } else {
        frag_seed = vec4(-1.0, -1.0, 0.0, 1.0);
    }
}
