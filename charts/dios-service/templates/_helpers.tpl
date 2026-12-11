{{- define "dios-service.name" -}}
{{- default .Release.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/*
Public Ingress hostname.
Precedence: ingress.host > ingress.subdomain + global.baseDomain > release name + baseDomain.
*/}}
{{- define "dios-service.ingress.host" -}}
{{- if .Values.ingress.host -}}
{{- .Values.ingress.host -}}
{{- else -}}
{{- $subdomain := default .Release.Name .Values.ingress.subdomain -}}
{{- $baseDomain := required "global.baseDomain is required when ingress.host is empty (set environments/<env>/defaults.yaml)" .Values.global.baseDomain -}}
{{- printf "%s.%s" $subdomain $baseDomain -}}
{{- end -}}
{{- end -}}

{{- define "dios-service.labels" -}}
app.kubernetes.io/name: {{ include "dios-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{- with .Values.release.version }}
app.kubernetes.io/version: {{ . | quote }}
{{- end }}
{{- end -}}

{{- define "dios-service.selectorLabels" -}}
app.kubernetes.io/name: {{ include "dios-service.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "dios-service.componentLabels" -}}
{{ include "dios-service.selectorLabels" .root }}
app.kubernetes.io/component: {{ .component }}
{{- end -}}

{{- define "dios-service.image" -}}
{{- $repo := required "image.repository is required" .Values.image.repository -}}
{{- $digest := required "image.digest is required" .Values.image.digest -}}
{{- printf "%s@%s" $repo $digest -}}
{{- end -}}

{{/*
Resolve image reference for a workload.
Optional workload.imageKey selects Values.images.<key>.digest (same repository).
Empty secondary digests skip that workload at render time.
*/}}
{{- define "dios-service.workloadImage" -}}
{{- $root := .root -}}
{{- $workload := .workload | default dict -}}
{{- $repo := required "image.repository is required" $root.Values.image.repository -}}
{{- $digest := $root.Values.image.digest -}}
{{- with $workload.imageKey -}}
  {{- $entry := index ($root.Values.images | default dict) . -}}
  {{- if and $entry $entry.digest -}}
    {{- $digest = $entry.digest -}}
  {{- else -}}
    {{- $digest = "" -}}
  {{- end -}}
{{- end -}}
{{- if $digest -}}
{{- printf "%s@%s" $repo $digest -}}
{{- end -}}
{{- end -}}

{{- define "dios-service.hasDigest" -}}
{{- if and .Values.image.digest (ne .Values.image.digest "") -}}true{{- end -}}
{{- end -}}

{{- define "dios-service.configChecksum" -}}
{{- .Values.config | toJson | sha256sum -}}
{{- end -}}

{{- define "dios-service.secretsChecksum" -}}
{{- .Values.sealedSecrets | toJson | sha256sum -}}
{{- end -}}

{{- define "dios-service.podSecurityContext" -}}
{{- $identity := .Values.defaults.podIdentity -}}
runAsNonRoot: true
runAsUser: {{ $identity.uid }}
runAsGroup: {{ $identity.gid }}
fsGroup: {{ $identity.gid }}
seccompProfile:
  type: RuntimeDefault
{{- end -}}

{{- define "dios-service.containerSecurityContext" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop:
    - ALL
{{- end -}}

{{- define "dios-service.imagePullSecrets" -}}
{{- with .Values.imagePullSecrets }}
imagePullSecrets:
{{- range . }}
  - name: {{ .name | quote }}
{{- end }}
{{- end }}
{{- end -}}

{{- define "dios-service.releaseEnv" -}}
- name: APP_VERSION
  value: {{ .Values.release.version | default "" | quote }}
- name: APP_COMMIT
  value: {{ .Values.release.commit | default "" | quote }}
- name: OTEL_SERVICE_VERSION
  value: {{ .Values.release.version | default "" | quote }}
{{- end -}}

{{- define "dios-service.envFrom" -}}
{{- $root := .root -}}
{{- $secrets := .secrets | default list -}}
envFrom:
  - configMapRef:
      name: {{ include "dios-service.name" $root }}
{{- range $secrets }}
  - secretRef:
      name: {{ . | quote }}
{{- end }}
{{- end -}}

{{- define "dios-service.resources" -}}
{{- $defaults := .root.Values.defaults.resources -}}
{{- $override := .resources | default dict -}}
{{- $requests := mergeOverwrite (deepCopy $defaults.requests) ($override.requests | default dict) -}}
{{- $limits := mergeOverwrite (deepCopy $defaults.limits) ($override.limits | default dict) -}}
requests:
{{- toYaml $requests | nindent 2 }}
limits:
{{- toYaml $limits | nindent 2 }}
{{- end -}}
