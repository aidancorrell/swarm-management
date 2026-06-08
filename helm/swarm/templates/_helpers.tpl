{{/* Expand the name of the chart. */}}
{{- define "swarm.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "swarm.fullname" -}}
{{- if .Values.fullnameOverride -}}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- $name := default .Chart.Name .Values.nameOverride -}}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}

{{- define "swarm.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/* Common labels */}}
{{- define "swarm.labels" -}}
helm.sh/chart: {{ include "swarm.chart" . }}
{{ include "swarm.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "swarm.selectorLabels" -}}
app.kubernetes.io/name: {{ include "swarm.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "swarm.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{ default (include "swarm.fullname" .) .Values.serviceAccount.name }}
{{- else -}}
{{ default "default" .Values.serviceAccount.name }}
{{- end -}}
{{- end -}}

{{/* Database URL — prefers externalDatabase, falls back to in-cluster postgres */}}
{{- define "swarm.databaseUrl" -}}
{{- if .Values.externalDatabase.url -}}
{{ .Values.externalDatabase.url }}
{{- else -}}
{{- $host := printf "%s-postgres" (include "swarm.fullname" .) -}}
{{- printf "postgresql+psycopg://%s:%s@%s:%d/%s" .Values.postgres.auth.user .Values.postgres.auth.password $host (.Values.postgres.service.port | int) .Values.postgres.auth.database -}}
{{- end -}}
{{- end -}}

{{/* Redis URL */}}
{{- define "swarm.redisUrl" -}}
{{- if .Values.externalRedis.url -}}
{{ .Values.externalRedis.url }}
{{- else -}}
{{- printf "redis://%s-redis:%d/0" (include "swarm.fullname" .) (.Values.redis.service.port | int) -}}
{{- end -}}
{{- end -}}

{{/* Resolved image string for a component */}}
{{- define "swarm.imageName" -}}
{{- $component := .component -}}
{{- $root := .root -}}
{{- $tag := default $root.Values.image.tag $component.image.tag -}}
{{- printf "%s/%s:%s" $root.Values.image.registry $component.image.repository $tag -}}
{{- end -}}
