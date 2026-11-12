#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#define ORT_API_MANUAL_INIT
#include <windows.h>
#include "onnxruntime_cxx_api.h"
#include "policy_ort.h"
#include <array>
#include <cmath>
#include <filesystem>
#include <memory>
#include <stdexcept>
#include <string>

namespace {
thread_local std::string error;
HMODULE runtime_library=nullptr;
std::wstring runtime_path;
struct Model {
    Ort::Env env{ORT_LOGGING_LEVEL_WARNING,"npc-policy"};
    Ort::SessionOptions options;
    std::unique_ptr<Ort::Session> session;
    std::int64_t width=0;
    explicit Model(const wchar_t* path) {
        options.SetIntraOpNumThreads(1); options.SetInterOpNumThreads(1);
        options.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_ALL);
        session=std::make_unique<Ort::Session>(env,path,options);
        const auto shape=session->GetInputTypeInfo(0).GetTensorTypeAndShapeInfo().GetShape();
        if(shape.size()!=2 || shape[1]<=0)throw std::runtime_error("expected dynamic rows x fixed features");
        width=shape[1];
    }
};
}

POLICY_API const char* policy_error(){return error.c_str();}
POLICY_API void* policy_open(const wchar_t* model,const wchar_t* metadata,const wchar_t* runtime){
    try {
        if(!model || !metadata || !runtime || !std::filesystem::exists(metadata))
            throw std::runtime_error("missing model metadata/runtime");
        const auto canonical=std::filesystem::weakly_canonical(runtime).wstring();
        if(runtime_library && canonical!=runtime_path)throw std::runtime_error("one runtime per process");
        if(!runtime_library){
            runtime_library=LoadLibraryW(runtime);
            if(!runtime_library)throw std::runtime_error("cannot load ONNX Runtime");
            const auto entry=reinterpret_cast<const OrtApiBase*(ORT_API_CALL*)()>(GetProcAddress(runtime_library,"OrtGetApiBase"));
            if(!entry || !entry()->GetApi(ORT_API_VERSION))throw std::runtime_error("ORT API mismatch");
            Ort::InitApi(entry()->GetApi(ORT_API_VERSION)); runtime_path=canonical;
        }
        error.clear();return new Model(model);
    }catch(const std::exception& e){error=e.what();return nullptr;}
}
POLICY_API int policy_score(void* handle,const float* features,int rows,int width,float* scores){
    try {
        if(!handle || !features || !scores || rows<=0)throw std::runtime_error("invalid inference buffer");
        auto& model=*static_cast<Model*>(handle);
        if(width!=model.width)throw std::runtime_error("feature width mismatch");
        const auto count=static_cast<std::size_t>(rows)*static_cast<std::size_t>(width);
        for(std::size_t i=0;i<count;++i)if(!std::isfinite(features[i]))throw std::runtime_error("nonfinite feature");
        const std::array<std::int64_t,2> shape{rows,width};
        auto memory=Ort::MemoryInfo::CreateCpu(OrtArenaAllocator,OrtMemTypeDefault);
        auto input=Ort::Value::CreateTensor<float>(memory,const_cast<float*>(features),count,shape.data(),shape.size());
        const char* inputs[]={"features"};const char* outputs[]={"scores"};
        auto result=model.session->Run(Ort::RunOptions{nullptr},inputs,&input,1,outputs,1);
        if(result[0].GetTensorTypeAndShapeInfo().GetElementCount()!=static_cast<std::size_t>(rows))
            throw std::runtime_error("invalid output shape");
        const auto* values=result[0].GetTensorData<float>();
        for(int i=0;i<rows;++i){if(!std::isfinite(values[i]))throw std::runtime_error("nonfinite score");scores[i]=values[i];}
        error.clear();return 1;
    }catch(const std::exception& e){error=e.what();return 0;}
}
POLICY_API void policy_close(void* handle){delete static_cast<Model*>(handle);}
