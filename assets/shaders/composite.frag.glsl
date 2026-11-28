#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_albedo_tex;
uniform sampler2D u_light_tex;
uniform sampler2D u_emissive_tex;
uniform vec3 u_ambient;
uniform float u_emissive_gain;

/* Composicao final preparada para ciclo dia/noite sem estouro branco (soft shoulder).
 * Preserva 100% fidelidade linear quando (u_ambient + light) <= 1.0 (dia limpo ou noite)
 * e comprime suavemente o excesso > 1.0 quando luzes se somam ao sol ou entre si.
 */
void main() {
    vec3 albedo = texture(u_albedo_tex, v_uv).rgb;
    vec3 light = texture(u_light_tex, v_uv).rgb;
    vec3 emissive = texture(u_emissive_tex, v_uv).rgb;
    vec3 total_light = u_ambient + light;
    vec3 excess = max(total_light - vec3(1.0), vec3(0.0));
    vec3 safe_light = min(total_light, vec3(1.0)) + excess / (vec3(1.0) + excess * 2.5);
    vec3 lit = albedo * safe_light + emissive * u_emissive_gain;
    frag_color = vec4(min(lit, vec3(1.0)), 1.0);
}
