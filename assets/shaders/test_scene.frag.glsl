#version 330 core

in vec2 v_uv;

layout(location = 0) out vec4 out_albedo;
layout(location = 1) out vec4 out_emissive;

uniform sampler2D u_occluder_tex;
uniform vec2 u_logical_size;
uniform float u_tile_size;
uniform vec2 u_player_pos;
uniform float u_player_radius;
uniform int u_show_occluders;
uniform int u_light_marker_count;
uniform vec2 u_light_markers[8];
uniform vec3 u_light_marker_colors[8];
uniform vec4 u_blocks[5];        // x, y, w, h (base)
uniform vec2 u_block_heights[5]; // front_h, roof_h

const int BLOCK_COUNT = 5;
const int MAX_MARKERS = 8;

/* Cena de teste 3/4 escalavel via u_logical_size e u_tile_size (sem dimensoes hardcoded). */
void main() {
    vec2 px = floor(vec2(v_uv.x * u_logical_size.x, (1.0 - v_uv.y) * u_logical_size.y));
    vec2 tile = floor(px / u_tile_size);
    vec2 local = mod(px, u_tile_size);

    // Calcadamento medieval no passo exato de u_tile_size
    float checker = mod(tile.x + tile.y, 2.0);
    vec3 albedo = mix(vec3(0.32, 0.30, 0.36), vec3(0.37, 0.35, 0.41), checker);
    if (local.x == 0.0 || local.y == 0.0) {
        albedo *= 0.82;
    }
    vec3 emissive = vec3(0.0);

    // 5 blocos 3/4: face frontal voltada ao sul + telhado visto de cima
    float roof_course = max(4.0, u_tile_size * 0.25);
    float win_half = max(3.0, u_tile_size * 0.18);
    for (int i = 0; i < BLOCK_COUNT; ++i) {
        vec4 b = u_blocks[i];
        float roof_h = u_block_heights[i].y;
        bool in_x = (px.x >= b.x && px.x < b.x + b.z);
        bool in_front = in_x && (px.y >= b.y && px.y < b.y + b.w);
        bool in_roof = in_x && (px.y >= b.y - roof_h && px.y < b.y);

        if (in_front) {
            albedo = vec3(0.76, 0.70, 0.62);
            bool beam = (px.x == b.x || px.x == b.x + b.z - 1.0 || mod(px.x - b.x, u_tile_size) == 0.0);
            bool sill = (px.y == b.y || px.y == b.y + b.w - 1.0);
            if (beam || sill) {
                albedo = vec3(0.27, 0.16, 0.12);
            }
            float wx = px.x - (b.x + b.z * 0.5);
            float wy = px.y - (b.y + b.w * 0.5);
            if (abs(wx) <= win_half && abs(wy) <= win_half) {
                albedo = vec3(0.30, 0.22, 0.14);
                emissive = vec3(0.92, 0.66, 0.24);
            }
        } else if (in_roof) {
            float row = mod(floor((px.y - (b.y - roof_h)) / roof_course), 2.0);
            albedo = mix(vec3(0.55, 0.23, 0.19), vec3(0.68, 0.32, 0.24), row);
            if (px.y == b.y - roof_h || px.x == b.x || px.x == b.x + b.z - 1.0) {
                albedo = vec3(0.24, 0.10, 0.12);
            }
        }
    }

    // Marcadores emissivos das fontes de luz proporcionais ao tile
    float marker_r = max(2.5, u_tile_size * 0.125);
    for (int j = 0; j < MAX_MARKERS; ++j) {
        if (j >= u_light_marker_count) {
            break;
        }
        float d = length(px + 0.5 - u_light_markers[j]);
        if (d <= marker_r) {
            albedo = vec3(0.96, 0.90, 0.72);
            emissive = max(emissive, u_light_marker_colors[j] * 1.15);
        }
    }

    // Placeholder circular do explorador (raio u_player_radius + contorno escuro)
    float dist_player = length(px + 0.5 - u_player_pos);
    if (dist_player <= u_player_radius + 2.0) {
        if (dist_player > u_player_radius - 1.0) {
            albedo = vec3(0.08, 0.06, 0.12);
        } else {
            albedo = vec3(0.36, 0.72, 0.44);
            if (dist_player <= u_player_radius * 0.30) {
                emissive = max(emissive, vec3(0.98, 0.85, 0.46));
            }
        }
    }

    // Overlay opcional [O] exibindo exatamente a camada de oclusores 3/4 em ciano
    if (u_show_occluders != 0 && texture(u_occluder_tex, v_uv).r > 0.5) {
        emissive = max(emissive, vec3(0.10, 0.75, 0.90));
    }

    out_albedo = vec4(albedo, 1.0);
    out_emissive = vec4(emissive, 1.0);
}
