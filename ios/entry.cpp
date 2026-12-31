#include <SDL3/SDL.h>
#include <SDL3/SDL_main.h>
#include <filesystem>
#include <string>
#include <stdlib.h>
#include <unistd.h>

int game_main();
void HostLogReady();
void HostLog(const char *, ...);

int main(int, char **) {
	const char * documents = SDL_GetUserFolder(SDL_FOLDER_DOCUMENTS);
	if (!documents) return 1;
	std::string root = std::string(documents) + "Jet2";
	std::error_code error;
	std::filesystem::create_directories(root, error);
	if (error || chdir(root.c_str())) return 1;
	setenv("JSRF_DATA", (root + "/game").c_str(), 1);
	setenv("JSRF_SAVE", (root + "/save").c_str(), 1);
	setenv("JSRF_INI", (root + "/jsrf.ini").c_str(), 1);
	HostLogReady();
	HostLog("iOS: starting Jet2 in Documents/Jet2");
	return game_main();
}
