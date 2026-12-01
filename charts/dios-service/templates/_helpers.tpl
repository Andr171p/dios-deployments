{{- define "dios.pod" -}}
serviceAccountName: {{ .Release.Name }}
automountServiceAccountToken: false
terminationGracePeriodSeconds: {{ .Values.terminationGracePeriodSeconds }}
nodeSelector:
  kubernetes.io/arch: amd64
securityContext:
  runAsNonRoot: true
  runAsUser: {{ .Values.podIdentity.uid }}
  runAsGroup: {{ .Values.podIdentity.gid }}
  seccompProfile: {type: RuntimeDefault}
{{- with .Values.imagePullSecrets }}
imagePullSecrets:
{{- range . }}
  - name: {{ . | quote }}
{{- end }}
{{- end }}
volumes:
  - name: tmp
    emptyDir: {sizeLimit: 512Mi}
{{- end }}

{{- define "dios.container" -}}
image: {{ printf "%s@%s" (required "repository required" .root.Values.repository) .root.Values.release.digest | quote }}
imagePullPolicy: IfNotPresent
securityContext:
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities: {drop: ["ALL"]}
volumeMounts:
  - {name: tmp, mountPath: /tmp}
envFrom:
  - configMapRef: {name: {{ .root.Release.Name }}}
{{- range .root.Values.existingSecrets }}
  - secretRef: {name: {{ . | quote }}}
{{- end }}
env:
  - name: OTEL_SERVICE_NAME
    value: {{ printf "%s-%s" .root.Release.Name .name | quote }}
resources: {{ toYaml (.resources | default .root.Values.resources) | nindent 2 }}
{{- end }}
