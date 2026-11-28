#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_tex;

/* Apresenta textura final em escala pixel-perfect ou overlay de UI RGBA. */
void main() {
    frag_color = texture(u_tex, v_uv);
}
