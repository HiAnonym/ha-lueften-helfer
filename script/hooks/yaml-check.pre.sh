# shellcheck shell=bash
# Cloud sessions export a GH_TOKEN scoped to this repository; zizmor sends it to the actions' repositories, which
# answer 401. Without it zizmor audits unauthenticated, as on a developer machine without a token.
if [[ ${CLAUDE_CODE_REMOTE:-} == "true" ]]; then
    unset GH_TOKEN GITHUB_TOKEN
fi
