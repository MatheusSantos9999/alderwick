#version 330 core

in vec2 v_uv;
out vec4 frag_color;

uniform sampler2D u_albedo_tex;
uniform sampler2D u_emissive_tex;
uniform sampler2D u_sdf_tex;
uniform sampler2D u_height_tex;

uniform vec2 u_camera_origin;
uniform vec2 u_view_world_size;
uniform vec2 u_world_size;
uniform float u_tile_size;
uniform vec3 u_ambient_rgb;
uniform float u_emissive_gain;
uniform int u_light_only;

uniform vec2 u_shadow_dir_2d;
uniform float u_shadow_length_scale;
uniform float u_shadow_strength;
uniform vec3 u_shadow_tint;

uniform int u_entity_count;
uniform vec2 u_entity_pos[8];
uniform float u_entity_radius[8];

uniform int u_light_count;
uniform vec2 u_light_pos[16];
uniform float u_light_radius[16];
uniform vec3 u_light_color[16];
uniform float u_light_intensity[16];
uniform int u_light_casts_shadow[16];
uniform float u_falloff_k;

const int MAX_LIGHTS = 16;
const int MAX_ENTITIES = 8;
const int SDF_MAX_STEPS = 40;
const int SUN_RAY_STEPS = 56;
const float PENUMBRA_K = 6.0;
const float WALL_HIT_MARGIN_TILES = 0.22;
const float HEIGHT_WORLD_SCALE_TILES = 3.125;
const float ENTITY_HEIGHT_TILES = 0.875;

/* Converte coordenada de mundo (topo-esquerda) para UV OpenGL (base-esquerda). */
vec2 world_to_map_uv(vec2 world_px) {
    return vec2(world_px.x / u_world_size.x, 1.0 - world_px.y / u_world_size.y);
}

/* Amostra o campo de distancia 2D (R16F) gerado por Jump Flooding (Rong & Tan, 2006). */
float sample_sdf(vec2 world_px) {
    vec2 uv = world_to_map_uv(world_px);
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        return 4096.0;
    }
    return texture(u_sdf_tex, uv).r;
}

/* Amostra a altura fisica normalizada [0, 1] da cidade (casas, Torre, arvores, muralha). */
float sample_height(vec2 world_px) {
    vec2 uv = world_to_map_uv(world_px);
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
        return 0.0;
    }
    return texture(u_height_tex, uv).r;
}

/* Sphere-tracing com penumbra suave contact-hardening de Inigo Quilez (rmshadows). */
float compute_sdf_soft_shadow(vec2 light_pos, vec2 frag_world) {
    vec2 delta = frag_world - light_pos;
    float dist = length(delta);
    float max_t = dist - (u_tile_size * WALL_HIT_MARGIN_TILES);
    if (max_t <= 2.0) {
        return 1.0;
    }
    vec2 dir = delta / dist;
    float res = 1.0;
    float t = 4.0;

    for (int i = 0; i < SDF_MAX_STEPS; ++i) {
        if (t >= max_t) {
            break;
        }
        float d = sample_sdf(light_pos + dir * t);
        if (d <= 0.5) {
            return 0.0;
        }
        res = min(res, PENUMBRA_K * d / t);
        t += max(d * 0.85, 2.0);
    }
    return clamp(res, 0.0, 1.0);
}

/* Heightfield Directional Raymarching (baseado em Horizon Mapping, Nelson Max 1988):
 * Marcha de frag_world em direcao ao Sol/Lua testando alturas de casas, arvores e Torre.
 */
float compute_heightfield_shadow(vec2 frag_world, float h_here) {
    if (u_shadow_strength <= 0.001 || h_here >= 0.96) {
        return 0.0;
    }
    vec2 to_sun = -u_shadow_dir_2d;
    float height_scale_px = u_tile_size * HEIGHT_WORLD_SCALE_TILES;
    float max_dist = (1.0 - h_here) * height_scale_px * u_shadow_length_scale;
    float step_len = max(4.0, max_dist / float(SUN_RAY_STEPS));
    float inv_proj = 1.0 / max(1.0, height_scale_px * u_shadow_length_scale);
    float occ = 0.0;

    for (int i = 1; i <= SUN_RAY_STEPS; ++i) {
        float s = (float(i) - 0.5) * step_len;
        if (s > max_dist) {
            break;
        }
        float ray_h = h_here + s * inv_proj + 0.045;
        float h_sample = sample_height(frag_world + to_sun * s);
        if (h_sample > ray_h) {
            occ = max(occ, smoothstep(0.0, 0.05, h_sample - ray_h));
            if (occ >= 0.99) {
                return 1.0;
            }
        }
    }
    return occ;
}

/* Projecao cisalhada (Skew Projection) de entidades (jogador e NPCs) no plano do chao.
 * Retorna mascara [0, 1] usando capsula projetada ao longo de u_shadow_dir_2d sem sobrepor o corpo.
 */
float compute_entity_shadow_mask(vec2 frag_world, float h_here) {
    if (u_shadow_strength <= 0.001 || h_here > 0.14) {
        return 0.0;
    }
    float mask = 0.0;
    vec2 cast_vec = u_shadow_dir_2d * (u_tile_size * ENTITY_HEIGHT_TILES * u_shadow_length_scale);
    float cast_len2 = max(1.0, dot(cast_vec, cast_vec));

    for (int i = 0; i < MAX_ENTITIES; ++i) {
        if (i >= u_entity_count) {
            break;
        }
        vec2 c = u_entity_pos[i];
        float r = u_entity_radius[i];
        vec2 rel = frag_world - c;
        // Nao escurece o proprio circulo do corpo do personagem (que esta acima do chao)
        if (length(rel) <= r + 1.5) {
            continue;
        }
        float proj = clamp(dot(rel, cast_vec) / cast_len2, 0.0, 1.0);
        vec2 closest = cast_vec * proj;
        float rad_at_p = mix(r * 0.95, r * 0.72, proj);
        float d = length(rel - closest);
        float soft = 1.0 - smoothstep(rad_at_p - 4.0, rad_at_p + 4.0, d);
        mask = max(mask, soft);
    }
    return mask;
}

/* Acumula luzes locais com falloff Frostbite normalizado + sombras suaves SDF. */
vec3 accumulate_local_lights(vec2 frag_world) {
    vec3 accum = vec3(0.0);
    for (int i = 0; i < MAX_LIGHTS; ++i) {
        if (i >= u_light_count) {
            break;
        }
        float radius = u_light_radius[i];
        float dist = length(frag_world - u_light_pos[i]);
        float norm_dist = dist / max(1.0, radius);
        if (norm_dist >= 1.0) {
            continue;
        }
        float vis = (u_light_casts_shadow[i] != 0)
            ? compute_sdf_soft_shadow(u_light_pos[i], frag_world)
            : 1.0;
        float win = clamp(1.0 - pow(norm_dist, 4.0), 0.0, 1.0);
        float atten = (win * win) / (1.0 + u_falloff_k * norm_dist * norm_dist);
        accum += u_light_color[i] * u_light_intensity[i] * atten * vis;
    }
    return accum;
}

/* Composicao final: mascara unica anti-double-darkening (Sol/Lua) + tocha SDF + emissivo. */
void main() {
    vec2 screen_uv = vec2(v_uv.x, 1.0 - v_uv.y);
    vec3 albedo = texture(u_albedo_tex, screen_uv).rgb;
    vec3 emissive = texture(u_emissive_tex, screen_uv).rgb;
    vec2 frag_world = u_camera_origin + screen_uv * u_view_world_size;

    float h_here = sample_height(frag_world);
    float bldg_shadow = compute_heightfield_shadow(frag_world, h_here);
    float ent_shadow = compute_entity_shadow_mask(frag_world, h_here);
    float unified_shadow = max(bldg_shadow, ent_shadow);

    vec3 sky_and_sun = mix(u_ambient_rgb, u_ambient_rgb * u_shadow_tint, unified_shadow * u_shadow_strength);
    vec3 local_light = accumulate_local_lights(frag_world);
    vec3 total_light = sky_and_sun + local_light;
    vec3 excess = max(total_light - vec3(1.0), vec3(0.0));
    vec3 safe_light = min(total_light, vec3(1.0)) + (excess * 0.42) / (vec3(0.42) + excess);
    if (u_light_only != 0) {
        frag_color = vec4(safe_light, 1.0);
        return;
    }
    vec3 lit = albedo * safe_light + emissive * u_emissive_gain;
    frag_color = vec4(min(lit, vec3(1.0)), 1.0);
}
