{{/*
Expand the name of the chart.
*/}}
{{- define "fastmcp-proxy.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "fastmcp-proxy.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "fastmcp-proxy.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "fastmcp-proxy.labels" -}}
helm.sh/chart: {{ include "fastmcp-proxy.chart" . }}
{{ include "fastmcp-proxy.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "fastmcp-proxy.selectorLabels" -}}
app.kubernetes.io/name: {{ include "fastmcp-proxy.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "fastmcp-proxy.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "fastmcp-proxy.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Return the proper image name
*/}}
{{- define "fastmcp-proxy.image" -}}
{{- $tag := .Values.image.tag | default .Chart.AppVersion -}}
{{- printf "%s:%s" .Values.image.repository $tag -}}
{{- end }}

{{/*
Return the servers config secret name
*/}}
{{- define "fastmcp-proxy.serversConfigName" -}}
{{- if .Values.servers.existingConfigMap }}
{{- .Values.servers.existingConfigMap }}
{{- else }}
{{- printf "%s-servers-config" (include "fastmcp-proxy.fullname" .) }}
{{- end }}
{{- end }}

{{/*
Return the API keys secret name
*/}}
{{- define "fastmcp-proxy.apiKeysSecretName" -}}
{{- if .Values.auth.existingSecret }}
{{- .Values.auth.existingSecret }}
{{- else }}
{{- printf "%s-api-keys" (include "fastmcp-proxy.fullname" .) }}
{{- end }}
{{- end }}

{{/*
Return the servers configuration as YAML
*/}}
{{- define "fastmcp-proxy.serversConfig" -}}
{{- .Values.servers.config | toYaml }}
{{- end }}

{{/*
Return API keys as JSON array
*/}}
{{- define "fastmcp-proxy.apiKeysJson" -}}
{{- .Values.auth.apiKeys | toJson }}
{{- end }}

{{/*
Return API keys as YAML in the expected api-keys.yaml format
*/}}
{{- define "fastmcp-proxy.apiKeysYaml" -}}
api_keys:
{{- if .Values.auth.apiKeys }}
  {{- range $key, $config := .Values.auth.apiKeys }}
  {{ $key }}:
    name: {{ $config.name | quote }}
    description: {{ $config.description | quote }}
    allowed_servers:
    {{- range $config.allowed_servers }}
      - {{ . | quote }}
    {{- end }}
    created_at: {{ $config.created_at | quote }}
  {{- end }}
{{- end }}
{{- end }}

{{/*
Return CORS origins as JSON array
*/}}
{{- define "fastmcp-proxy.corsOriginsJson" -}}
{{- .Values.cors.origins | toJson }}
{{- end }}

{{/*
Return CORS methods as JSON array
*/}}
{{- define "fastmcp-proxy.corsMethodsJson" -}}
{{- .Values.cors.allowMethods | toJson }}
{{- end }}

{{/*
Return CORS headers as JSON array
*/}}
{{- define "fastmcp-proxy.corsHeadersJson" -}}
{{- .Values.cors.allowHeaders | toJson }}
{{- end }}
