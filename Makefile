.DEFAULT_GOAL := build

export BUILD_ROOT BUILD_DIR PRESET CONFIG BUILD_TESTING SANITIZE CMAKE_ARGS CTEST_ARGS
export LLVM_DIR LLVM_CONFIG LINT_DATABASE CONAN_HOST_PROFILE CONAN_BUILD_PROFILE WITH_CLI CACHE_ONLY

.PHONY: build configure test fixtures sanitize lint clean provision provision-managed provision-fixtures update-lock format format-check format-audit tools-shared-scalar tools-ctest-junit

build configure test fixtures sanitize lint clean provision provision-managed update-lock:
	@python3 -B cmake/workflow.py $@

provision-fixtures:
	@python3 -B tests/differential/fixture_images.py --provision

format format-check format-audit:
	@cmake -DACTION=$@ -P cmake/quality.cmake

tools-shared-scalar:
	@sh tools/build-shared-scalar.sh

tools-ctest-junit:
	@sh tools/build-ctest-junit.sh
