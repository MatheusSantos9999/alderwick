#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_albedo_tex;
uniform sampler2D u_light_tex;
uniform sampler2D u_emissive_tex;
uniform float u_emissive_gain;
uniform float u_fade_alpha;

/* Compoe albedo nitido 960x540 com lightmap escalado, emissivo e fade de transicao. */
void main() {
    vec2 screen_uv = vec2(v_uv.x, 1.0 - v_uv.y);
    vec3 albedo = texture(u_albedo_tex, screen_uv).rgb;
    vec3 light = texture(u_light_tex, v_uv).rgb;
    vec3 emissive = texture(u_emissive_tex, screen_uv).rgb;
    vec3 lit = albedo * light + emissive * u_emissive_gain;
    vec3 over = max(lit - vec3(0.88), vec3(0.0));
    vec3 soft_lit = min(lit, vec3(0.88)) + (over * 0.12) / (vec3(0.12) + over);
    float fade = clamp(1.0 - u_fade_alpha, 0.0, 1.0);
    frag_color = vec4(min(soft_lit, vec3(1.0)) * fade, 1.0);
}
