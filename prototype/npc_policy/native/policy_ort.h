#pragma once
#ifdef _WIN32
#define POLICY_API extern "C" __declspec(dllexport)
#else
#define POLICY_API extern "C"
#endif
POLICY_API void* policy_open(const wchar_t* model,const wchar_t* metadata,const wchar_t* runtime);
POLICY_API int policy_score(void* handle,const float* features,int rows,int width,float* scores);
POLICY_API void policy_close(void* handle);
POLICY_API const char* policy_error();
