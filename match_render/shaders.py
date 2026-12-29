# -*- coding: utf-8 -*-
"""Shaders GLSL 330 core du moteur 3D moderne (PBR, ombres, instancing)."""

LIGHTING_COMMON = r"""
const float PI = 3.14159265359;

float D_GGX(float NoH, float rough) {
    float a = max(0.045, rough * rough);
    float a2 = a * a;
    float d = (NoH * NoH) * (a2 - 1.0) + 1.0;
    return a2 / max(1e-5, PI * d * d);
}

float G_Smith(float NoV, float NoL, float rough) {
    float k = (rough + 1.0);
    k = (k * k) / 8.0;
    float gv = NoV / (NoV * (1.0 - k) + k + 1e-5);
    float gl = NoL / (NoL * (1.0 - k) + k + 1e-5);
    return gv * gl;
}

vec3 fresnel_schlick(float cosT, vec3 F0) {
    return F0 + (1.0 - F0) * pow(clamp(1.0 - cosT, 0.0, 1.0), 5.0);
}

vec3 pbr_direct(vec3 N, vec3 V, vec3 L, vec3 lightCol, vec3 albedo, float rough, float metallic, vec3 F0) {
    vec3 H = normalize(L + V + vec3(1e-6));
    float NoL = max(dot(N, L), 0.0);
    if (NoL <= 0.0) return vec3(0.0);
    float NoV = max(dot(N, V), 0.0001);
    float NoH = max(dot(N, H), 0.0);
    float VoH = max(dot(V, H), 0.0);
    float D = D_GGX(NoH, rough);
    float G = G_Smith(NoV, NoL, rough);
    vec3 F = fresnel_schlick(VoH, F0);
    vec3 spec = (D * G * F) / max(0.001, 4.0 * NoV * NoL);
    vec3 kd = (vec3(1.0) - F) * (1.0 - metallic);
    return (kd * albedo / PI + spec) * lightCol * NoL;
}

vec3 point_light(vec3 N, vec3 V, vec3 world, vec3 pos, vec3 col, vec3 albedo, float rough, float metallic, vec3 F0) {
    vec3 toL = pos - world;
    float dist = length(toL);
    vec3 L = toL / max(0.001, dist);
    float att = 1.0 / (1.0 + 0.024 * dist * dist);
    float NoL = max(dot(N, L), 0.0);
    if (NoL <= 0.0) return vec3(0.0);
    vec3 H = normalize(L + V + vec3(1e-6));
    float NoH = max(dot(N, H), 0.0);
    float spec_pow = mix(10.0, 90.0, 1.0 - rough);
    float spec = pow(NoH, spec_pow) * mix(0.30, 0.85, metallic);
    return (albedo * 0.72 + F0 * spec) * col * att * NoL;
}

float shadow_pcf(sampler2D shadowMap, vec4 shadowPos, vec3 N, vec3 L, vec2 texel, int enabled) {
    if (enabled == 0) return 1.0;
    vec3 proj = shadowPos.xyz / max(1e-5, shadowPos.w);
    proj = proj * 0.5 + 0.5;
    if (proj.x < 0.002 || proj.x > 0.998 || proj.y < 0.002 || proj.y > 0.998 || proj.z > 1.0) return 1.0;
    float bias = max(0.0015 * (1.0 - max(dot(N, L), 0.0)), 0.00055);
    float lit = 0.0;
    lit += (proj.z - bias > texture(shadowMap, proj.xy + vec2(-0.5, -0.5) * texel).r) ? 0.0 : 1.0;
    lit += (proj.z - bias > texture(shadowMap, proj.xy + vec2(0.5, -0.5) * texel).r) ? 0.0 : 1.0;
    lit += (proj.z - bias > texture(shadowMap, proj.xy + vec2(-0.5, 0.5) * texel).r) ? 0.0 : 1.0;
    lit += (proj.z - bias > texture(shadowMap, proj.xy + vec2(0.5, 0.5) * texel).r) ? 0.0 : 1.0;
    return lit * 0.25;
}
"""

MAIN_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_color;
in vec2 in_uv;
uniform mat4 uVP;
uniform mat4 uShadowVP;
uniform mat4 uModel;
out vec3 vWorld;
out vec3 vNormal;
out vec3 vColor;
out vec2 vUv;
out vec4 vShadowPos;
void main() {
    vec4 world = uModel * vec4(in_pos, 1.0);
    vWorld = world.xyz;
    vNormal = normalize(mat3(uModel) * in_normal);
    vColor = in_color;
    vUv = in_uv;
    vShadowPos = uShadowVP * world;
    gl_Position = uVP * world;
}
"""

MAIN_FRAG = r"""
#version 330 core
in vec3 vWorld;
in vec3 vNormal;
in vec3 vColor;
in vec2 vUv;
in vec4 vShadowPos;
uniform vec3 uCameraPos;
uniform float uRoughness;
uniform float uMetallic;
uniform float uEmissive;
uniform float uOpacity;
uniform float uLightBoost;
uniform int uUseAlbedo;
uniform int uUseNormalMap;
uniform int uUseRoughMap;
uniform int uShadowOn;
uniform sampler2D uAlbedoMap;
uniform sampler2D uNormalMap;
uniform sampler2D uRoughMap;
uniform sampler2D uShadowMap;
uniform vec2 uShadowTexel;
out vec4 FragColor;
""" + LIGHTING_COMMON + r"""
void main() {
    vec3 albedo = vColor;
    float alpha = 1.0;
    if (uUseAlbedo == 1) {
        vec4 t = texture(uAlbedoMap, vUv);
        albedo *= t.rgb;
        alpha = t.a;
    }
    vec3 N = normalize(vNormal);
    if (uUseNormalMap == 1) {
        vec3 nt = texture(uNormalMap, vUv).rgb * 2.0 - 1.0;
        N = normalize(N + vec3(nt.x, nt.y, 0.0) * 0.58);
    }
    vec3 V = normalize(uCameraPos - vWorld);
    float rough = clamp(uRoughness, 0.05, 1.0);
    if (uUseRoughMap == 1) rough = clamp(rough * texture(uRoughMap, vUv).r, 0.05, 1.0);
    float metallic = clamp(uMetallic, 0.0, 1.0);
    vec3 F0 = mix(vec3(0.04), albedo, metallic);
    vec3 L = normalize(vec3(0.32, -0.42, 0.85));
    float shadow = shadow_pcf(uShadowMap, vShadowPos, N, L, uShadowTexel, uShadowOn);
    vec3 color = vec3(0.0);
    color += pbr_direct(N, V, L, vec3(1.0, 0.93, 0.82) * (1.72 * shadow * uLightBoost), albedo, rough, metallic, F0);
    // lumières de salle (plafond)
    color += point_light(N, V, vWorld, vec3(-12.0, -2.0, 9.2), vec3(0.84, 0.91, 1.0) * 0.95 * uLightBoost, albedo, rough, metallic, F0);
    color += point_light(N, V, vWorld, vec3(12.0, 5.0, 9.0), vec3(1.0, 0.90, 0.74) * 0.90 * uLightBoost, albedo, rough, metallic, F0);
    // ambiance hémisphérique chaude/froide
    float hemi = N.z * 0.5 + 0.5;
    vec3 ambient = mix(vec3(0.042, 0.058, 0.088), vec3(0.15, 0.19, 0.26), hemi) * 0.78;
    color += albedo * ambient * (1.0 - metallic * 0.55);
    color += albedo * uEmissive;
    float fog = clamp((length(uCameraPos - vWorld) - 34.0) / 80.0, 0.0, 0.35);
    color = mix(color, vec3(0.025, 0.045, 0.075), fog);
    FragColor = vec4(color, uOpacity * alpha);
}
"""

SHADOW_STATIC_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in vec3 in_color;
in vec2 in_uv;
uniform mat4 uLightVP;
uniform mat4 uModel;
uniform float uKeep;
void main() {
    float keep = (in_normal.x + in_color.x + in_color.y + in_uv.x) * uKeep;
    vec4 world = uModel * vec4(in_pos, 1.0);
    gl_Position = uLightVP * vec4(world.xyz + vec3(keep, 0.0, 0.0), 1.0);
}
"""

SHADOW_STATIC_FRAG = r"""
#version 330 core
void main() {}
"""

INSTANCED_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in vec4 iM0;
in vec4 iM1;
in vec4 iM2;
in vec3 iScale;
in vec4 iColor;
in vec4 iParams;
uniform mat4 uVP;
uniform mat4 uShadowVP;
out vec3 vWorld;
out vec3 vNormal;
out vec3 vColor;
out vec2 vUv;
out vec4 vShadowPos;
out float vRough;
out float vMetal;
out float vEmissive;
void main() {
    vec3 local = in_pos * iScale;
    vec3 world = iM0.xyz * local.x + iM1.xyz * local.y + iM2.xyz * local.z + vec3(iM0.w, iM1.w, iM2.w);
    mat3 R = mat3(iM0.xyz, iM1.xyz, iM2.xyz);
    vec3 nrm = normalize(R * (in_normal / max(iScale, vec3(0.0001))));
    vWorld = world;
    vNormal = nrm;
    vColor = iColor.rgb;
    vUv = vec2(0.0);
    vRough = iParams.x;
    vMetal = iParams.y;
    vEmissive = iParams.z;
    vShadowPos = uShadowVP * vec4(world, 1.0);
    gl_Position = uVP * vec4(world, 1.0);
}
"""

INSTANCED_FRAG = r"""
#version 330 core
in vec3 vWorld;
in vec3 vNormal;
in vec3 vColor;
in vec2 vUv;
in vec4 vShadowPos;
in float vRough;
in float vMetal;
in float vEmissive;
uniform vec3 uCameraPos;
uniform float uLightBoost;
uniform int uShadowOn;
uniform sampler2D uShadowMap;
uniform vec2 uShadowTexel;
out vec4 FragColor;
""" + LIGHTING_COMMON + r"""
void main() {
    vec3 albedo = vColor;
    vec3 N = normalize(vNormal);
    vec3 V = normalize(uCameraPos - vWorld);
    float rough = clamp(vRough, 0.05, 1.0);
    float metallic = clamp(vMetal, 0.0, 1.0);
    vec3 F0 = mix(vec3(0.04), albedo, metallic);
    vec3 L = normalize(vec3(0.32, -0.42, 0.85));
    float shadow = shadow_pcf(uShadowMap, vShadowPos, N, L, uShadowTexel, uShadowOn);
    vec3 color = vec3(0.0);
    color += pbr_direct(N, V, L, vec3(1.0, 0.93, 0.82) * (1.72 * shadow * uLightBoost), albedo, rough, metallic, F0);
    color += point_light(N, V, vWorld, vec3(-12.0, -2.0, 9.2), vec3(0.84, 0.91, 1.0) * 0.95 * uLightBoost, albedo, rough, metallic, F0);
    color += point_light(N, V, vWorld, vec3(12.0, 5.0, 9.0), vec3(1.0, 0.90, 0.74) * 0.90 * uLightBoost, albedo, rough, metallic, F0);
    float hemi = N.z * 0.5 + 0.5;
    vec3 ambient = mix(vec3(0.042, 0.058, 0.088), vec3(0.15, 0.19, 0.26), hemi) * 0.78;
    color += albedo * ambient * (1.0 - metallic * 0.55);
    color += albedo * vEmissive;
    FragColor = vec4(color, 1.0);
}
"""

SHADOW_INSTANCED_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in vec4 iM0;
in vec4 iM1;
in vec4 iM2;
in vec3 iScale;
in vec4 iColor;
in vec4 iParams;
uniform mat4 uLightVP;
uniform float uKeep;
void main() {
    vec3 local = in_pos * iScale;
    vec3 world = iM0.xyz * local.x + iM1.xyz * local.y + iM2.xyz * local.z + vec3(iM0.w, iM1.w, iM2.w);
    float keep = (in_normal.x + iColor.x + iParams.x) * uKeep;
    gl_Position = uLightVP * vec4(world + vec3(keep, 0.0, 0.0), 1.0);
}
"""

SHADOW_INSTANCED_FRAG = r"""
#version 330 core
void main() {}
"""

# --- Personnages skinnés (Phase 4) : 17 os, 4 influences par sommet --------
SKIN_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in float in_mat;
in vec4 in_joints;
in vec4 in_weights;
uniform mat4 uVP;
uniform mat4 uShadowVP;
uniform mat4 uBones[17];
out vec3 vWorld;
out vec3 vNormal;
out float vMat;
out vec4 vShadowPos;
void main() {
    int j0 = int(in_joints.x + 0.5);
    int j1 = int(in_joints.y + 0.5);
    int j2 = int(in_joints.z + 0.5);
    int j3 = int(in_joints.w + 0.5);
    mat4 skin = in_weights.x * uBones[j0] + in_weights.y * uBones[j1]
              + in_weights.z * uBones[j2] + in_weights.w * uBones[j3];
    vec4 world = skin * vec4(in_pos, 1.0);
    vWorld = world.xyz;
    vNormal = normalize(mat3(skin) * in_normal);
    vMat = in_mat;
    vShadowPos = uShadowVP * world;
    gl_Position = uVP * world;
}
"""

SKIN_FRAG = r"""
#version 330 core
in vec3 vWorld;
in vec3 vNormal;
in float vMat;
in vec4 vShadowPos;
uniform vec3 uCameraPos;
uniform float uLightBoost;
uniform int uShadowOn;
uniform sampler2D uShadowMap;
uniform vec2 uShadowTexel;
uniform vec3 uColPrimary;
uniform vec3 uColShorts;
uniform vec3 uColTrim;
uniform vec3 uColSocks;
uniform vec3 uColSkin;
uniform vec3 uColHair;
uniform vec3 uColShoe;
uniform vec3 uColGlove;
uniform vec3 uColSole;
uniform vec3 uColBand;
out vec4 FragColor;
""" + LIGHTING_COMMON + r"""
void main() {
    int id = int(vMat + 0.5);
    vec3 albedo = uColPrimary;
    float rough = 0.62;
    if (id == 0) { albedo = uColSkin; rough = 0.56; }
    else if (id == 1) { albedo = uColHair; rough = 0.72; }
    else if (id == 2) { albedo = uColPrimary; rough = 0.60; }
    else if (id == 3) { albedo = uColShorts; rough = 0.68; }
    else if (id == 4) { albedo = uColSocks; rough = 0.70; }
    else if (id == 5) { albedo = uColShoe; rough = 0.42; }
    else if (id == 6) { albedo = uColTrim; rough = 0.54; }
    else if (id == 7) { albedo = uColGlove; rough = 0.55; }
    else if (id == 8) { albedo = uColBand; rough = 0.42; }
    else if (id == 9) { albedo = uColSole; rough = 0.76; }
    vec3 N = normalize(vNormal);
    vec3 V = normalize(uCameraPos - vWorld);
    float metallic = 0.02;
    vec3 F0 = mix(vec3(0.04), albedo, metallic);
    vec3 L = normalize(vec3(0.32, -0.42, 0.85));
    float shadow = shadow_pcf(uShadowMap, vShadowPos, N, L, uShadowTexel, uShadowOn);
    vec3 color = vec3(0.0);
    color += pbr_direct(N, V, L, vec3(1.0, 0.93, 0.82) * (1.72 * shadow * uLightBoost), albedo, rough, metallic, F0);
    color += point_light(N, V, vWorld, vec3(-12.0, -2.0, 9.2), vec3(0.84, 0.91, 1.0) * 0.95 * uLightBoost, albedo, rough, metallic, F0);
    color += point_light(N, V, vWorld, vec3(12.0, 5.0, 9.0), vec3(1.0, 0.90, 0.74) * 0.90 * uLightBoost, albedo, rough, metallic, F0);
    float hemi = N.z * 0.5 + 0.5;
    vec3 ambient = mix(vec3(0.042, 0.058, 0.088), vec3(0.15, 0.19, 0.26), hemi) * 0.78;
    color += albedo * ambient * (1.0 - metallic * 0.55);
    // léger liseré de rim light (détache les silhouettes sur le fond sombre)
    color += vec3(0.55, 0.68, 0.82) * pow(1.0 - max(dot(N, V), 0.0), 3.2) * 0.10;
    // occlusion douce des plis / membres
    color *= mix(0.84, 1.0, clamp(N.z * 0.5 + 0.72, 0.0, 1.0));
    FragColor = vec4(color, 1.0);
}
"""

SKIN_SHADOW_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in float in_mat;
in vec4 in_joints;
in vec4 in_weights;
uniform mat4 uLightVP;
uniform mat4 uBones[17];
uniform float uKeep;
void main() {
    int j0 = int(in_joints.x + 0.5);
    int j1 = int(in_joints.y + 0.5);
    int j2 = int(in_joints.z + 0.5);
    int j3 = int(in_joints.w + 0.5);
    mat4 skin = in_weights.x * uBones[j0] + in_weights.y * uBones[j1]
              + in_weights.z * uBones[j2] + in_weights.w * uBones[j3];
    vec4 world = skin * vec4(in_pos, 1.0);
    float keep = (in_normal.x + in_mat + in_weights.x) * uKeep;
    gl_Position = uLightVP * vec4(world.xyz + vec3(keep, 0.0, 0.0), 1.0);
}
"""

SKIN_SHADOW_FRAG = r"""
#version 330 core
void main() {}
"""

FX_VERT = r"""
#version 330 core
in vec3 in_pos;
in vec3 in_normal;
in vec4 in_color;
uniform mat4 uVP;
uniform float uKeep;
out vec4 vColor;
void main() {
    vColor = in_color;
    float keep = in_normal.x * uKeep;
    gl_Position = uVP * vec4(in_pos + vec3(keep, 0.0, 0.0), 1.0);
}
"""

FX_FRAG = r"""
#version 330 core
in vec4 vColor;
uniform float uIntensity;
out vec4 FragColor;
void main() {
    FragColor = vec4(vColor.rgb * vColor.a * uIntensity, vColor.a * uIntensity);
}
"""

POST_VERT = r"""
#version 330 core
in vec2 in_pos;
out vec2 vUv;
void main() {
    vUv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

BRIGHT_FRAG = r"""
#version 330 core
in vec2 vUv;
uniform sampler2D uScene;
uniform float uThreshold;
out vec4 FragColor;
void main() {
    vec2 t = 1.0 / vec2(textureSize(uScene, 0));
    vec3 c = texture(uScene, vUv + t * vec2(-0.5, -0.5)).rgb
           + texture(uScene, vUv + t * vec2(0.5, -0.5)).rgb
           + texture(uScene, vUv + t * vec2(-0.5, 0.5)).rgb
           + texture(uScene, vUv + t * vec2(0.5, 0.5)).rgb;
    c *= 0.25;
    float br = max(c.r, max(c.g, c.b));
    float knee = smoothstep(uThreshold, uThreshold + 0.45, br);
    FragColor = vec4(c * knee, 1.0);
}
"""

BLUR_FRAG = r"""
#version 330 core
in vec2 vUv;
uniform sampler2D uTex;
uniform vec2 uDir;
out vec4 FragColor;
void main() {
    vec3 c = texture(uTex, vUv).rgb * 0.227027;
    c += (texture(uTex, vUv + uDir * 1.3846).rgb + texture(uTex, vUv - uDir * 1.3846).rgb) * 0.316216;
    c += (texture(uTex, vUv + uDir * 3.2307).rgb + texture(uTex, vUv - uDir * 3.2307).rgb) * 0.070270;
    FragColor = vec4(c, 1.0);
}
"""

POST_FRAG = r"""
#version 330 core
in vec2 vUv;
uniform sampler2D uScene;
uniform sampler2D uBloom;
uniform float uExposure;
uniform float uBloomStrength;
uniform float uGrain;
uniform float uTime;
uniform int uUseBloom;
uniform int uUseFxaa;
out vec4 FragColor;

vec3 aces(vec3 x) {
    return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0);
}

float luma(vec3 c) {
    return dot(c, vec3(0.299, 0.587, 0.114));
}

vec3 tonemap(vec2 uv) {
    vec3 c = texture(uScene, uv).rgb;
    if (uUseBloom == 1) c += texture(uBloom, uv).rgb * uBloomStrength;
    c *= uExposure;
    c = aces(c);
    // contraste/légère chaleur
    c = pow(c, vec3(1.0 / 2.2));
    float v = smoothstep(0.98, 0.28, length((uv - 0.5) * vec2(1.05, 1.15)));
    c *= mix(0.68, 1.0, v);
    c = (c - 0.5) * 1.04 + 0.5;
    return c;
}

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

void main() {
    vec2 uv = vUv;
    vec3 c = tonemap(uv);
    if (uUseFxaa == 1) {
        vec2 t = 1.0 / vec2(textureSize(uScene, 0));
        vec3 n = tonemap(uv + vec2(0.0, t.y));
        vec3 s = tonemap(uv - vec2(0.0, t.y));
        vec3 e = tonemap(uv + vec2(t.x, 0.0));
        vec3 w = tonemap(uv - vec2(t.x, 0.0));
        float lc = luma(c); float ln = luma(n); float ls = luma(s);
        float le = luma(e); float lw = luma(w);
        float lmin = min(lc, min(min(ln, ls), min(le, lw)));
        float lmax = max(lc, max(max(ln, ls), max(le, lw)));
        float edge = lmax - lmin;
        if (edge > 0.085) {
            vec2 dir = vec2(ls - ln, le - lw);
            float dlen = length(dir);
            if (dlen > 1e-4) {
                dir = dir / dlen * t * 1.0;
                vec3 a = tonemap(uv + dir);
                vec3 b = tonemap(uv - dir);
                vec3 avg = (a + b + c * 2.0) * 0.25;
                float blend = clamp((edge - 0.085) * 2.0, 0.0, 0.42);
                c = mix(c, avg, blend);
            }
        }
    }
    float g = hash12(gl_FragCoord.xy + vec2(uTime * 61.0, uTime * 37.0)) - 0.5;
    c += g * uGrain;
    FragColor = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""
