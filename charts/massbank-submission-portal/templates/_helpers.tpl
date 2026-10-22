{{/*
Expand the name of the chart.
*/}}
{{- define "massbank-submission-portal.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "massbank-submission-portal.fullname" -}}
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
{{- define "massbank-submission-portal.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "massbank-submission-portal.labels" -}}
helm.sh/chart: {{ include "massbank-submission-portal.chart" . }}
{{ include "massbank-submission-portal.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "massbank-submission-portal.selectorLabels" -}}
app.kubernetes.io/name: {{ include "massbank-submission-portal.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "massbank-submission-portal.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "massbank-submission-portal.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Database host, account and password secret used by the portal itself.
*/}}
{{- define "massbank-submission-portal.dbHost" -}}
{{- default (printf "%s-postgres" .Release.Name) .Values.database.host }}
{{- end }}

{{- define "massbank-submission-portal.dbUser" -}}
{{- if .Values.database.dedicatedUser }}{{ .Values.database.portalUsername }}{{ else }}{{ .Values.username }}{{ end }}
{{- end }}

{{- define "massbank-submission-portal.dbPasswordSecret" -}}
{{- if .Values.database.dedicatedUser }}{{ .Values.database.portalPasswordSecret }}{{ else }}postgres-pw{{ end }}
{{- end }}

{{/*
Postgres names are put into SQL, so only allow plain identifiers.
*/}}
{{- define "massbank-submission-portal.checkIdentifiers" -}}
{{- range $what, $name := dict "database.name" .Values.database.name "database.portalUsername" .Values.database.portalUsername "username" .Values.username }}
{{- if not (regexMatch "^[a-z_][a-z0-9_]{0,62}$" $name) }}
{{- fail (printf "%s must be a plain postgres name (a-z, 0-9, _), got %q" $what $name) }}
{{- end }}
{{- end }}
{{- end }}
