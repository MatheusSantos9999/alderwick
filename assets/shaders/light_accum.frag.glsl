#version 330 core

in vec2 v_world_pos;
out vec4 frag_color;

uniform sampler2D u_shadow_atlas;
uniform vec2 u_light_pos;
uniform float u_light_radius;
uniform vec3 u_light_color;
uniform float u_light_intensity;
uniform int u_slot_index;
uniform int u_max_slots;
uniform int u_shadow_width;
uniform int u_casts_shadow;
uniform float u_shadow_bias;
uniform float u_falloff_k;
uniform float u_pcf_near;
uniform float u_pcf_far;

#ifndef PCF_HALF_TAPS
#define PCF_HALF_TAPS 3
#endif

const float PI = 3.14159265359;
const float TWO_PI = 6.28318530718;

/* Acumulo aditivo (GL_ONE, GL_ONE) com shadow map 1D + PCF suave + falloff Frostbite.
 * Orcamento documentado: exatamente (2 * PCF_HALF_TAPS + 1) leituras R16F por pixel
 * iluminado (3 em Baixo/iGPU-sim, 5 em Medio, 7 em Alto) em atlas de 4 KB quente em L1.
 * EXTENSAO FUTURA: amostrar u_normal_tex aqui e multiplicar por NdotL quando habilitado.
 */
void main() {
    vec2 delta = v_world_pos - u_light_pos;
    float dist = length(delta);
    float norm_dist = dist / u_light_radius;
    if (norm_dist >= 1.0) {
        discard;
    }

    float visibility = 1.0;
    if (u_casts_shadow != 0 && dist > 1.5) {
        float angle = atan(delta.y, delta.x);
        float base_u = fract((angle + PI) / TWO_PI);
        float row_v = (float(u_slot_index) + 0.5) / float(u_max_slots);
        float step_u = (1.0 / float(u_shadow_width)) * mix(u_pcf_near, u_pcf_far, norm_dist);

        float lit_sum = 0.0;
        float weight_sum = 0.0;
        for (int k = -PCF_HALF_TAPS; k <= PCF_HALF_TAPS; ++k) {
            float weight = float(PCF_HALF_TAPS + 1 - abs(k));
            float sample_u = fract(base_u + float(k) * step_u);
            float occ_dist = texture(u_shadow_atlas, vec2(sample_u, row_v)).r;
            float sample_lit = step(norm_dist - u_shadow_bias, occ_dist);
            lit_sum += sample_lit * weight;
            weight_sum += weight;
        }
        visibility = lit_sum / weight_sum;
    }

    // Atenuacao suave normalizada com janela Frostbite (identica para qualquer raio)
    float window = clamp(1.0 - pow(norm_dist, 4.0), 0.0, 1.0);
    float attenuation = (window * window) / (1.0 + u_falloff_k * norm_dist * norm_dist);
    vec3 contrib = u_light_color * u_light_intensity * attenuation * visibility;
    frag_color = vec4(contrib, 1.0);
}
