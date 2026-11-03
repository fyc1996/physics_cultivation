#include "engine.hpp"
#include <memory>
#include <stdexcept>
#define API extern "C" __declspec(dllexport)
namespace { thread_local std::string output; thread_local std::string error; }
API const char* sw_error(){return error.c_str();}
API void* sw_create(int count,int seed,int scarcity) {try{error.clear();return new shared::World(count,seed,scarcity);}catch(const std::exception& e){error=e.what();return nullptr;}}
API void sw_destroy(void* h){delete static_cast<shared::World*>(h);}
API const char* sw_state(void* h){try{output=static_cast<shared::World*>(h)->json();return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API const char* sw_diagnostics(void* h){try{output=static_cast<shared::World*>(h)->diagnostics();return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API const char* sw_seal_history(void* h){try{auto& w=*static_cast<shared::World*>(h);w.seal_history();output=w.history_counts();return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API const char* sw_history_counts(void* h){try{output=static_cast<shared::World*>(h)->history_counts();return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API const char* sw_command(void* h,const char* id,int actor,const char* verb,int target,int item,long long quantity,long long price){try{output=shared::receipt_json(static_cast<shared::World*>(h)->command(id,{actor,target,item,verb,quantity,price}));return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API int sw_advance(void* h,long long seconds){try{static_cast<shared::World*>(h)->advance(seconds);return 1;}catch(const std::exception& e){error=e.what();return 0;}}
API const char* sw_dump(void* h){try{output=static_cast<shared::World*>(h)->dump();return output.c_str();}catch(const std::exception& e){error=e.what();return nullptr;}}
API int sw_restore(void* h,const char* bytes){try{static_cast<shared::World*>(h)->restore(bytes);return 1;}catch(const std::exception& e){error=e.what();return 0;}}
