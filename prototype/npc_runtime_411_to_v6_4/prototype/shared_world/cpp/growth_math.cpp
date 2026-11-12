#include "cultivation/content.hpp"
#include "preparation_content.hpp"
#include <algorithm>
#include <stdexcept>

#define API extern "C" __declspec(dllexport)
namespace {
using I = std::int64_t;
thread_local std::string error;
void need(bool ok) { if(!ok)throw std::invalid_argument("invalid native preparation arguments"); }
void duration(I value) {need(value>=0 && value<=360*cultivation::day);}
I point_seconds(I score) {return (score<40?8:score<80?24:72)*3600;}
}
API const char* gm_error(){return error.c_str();}
API const char* gm_content_binding(){return preparation_content_binding;}
API int gm_growth(const char* stage,const char* method,const int* roots,I progress,I n,I d,I seconds,I* out) {
    try {
        duration(seconds);need(roots && out && progress>=0 && progress<=10000);
        const auto catalog=cultivation::compiled_catalog();
        cultivation::Aptitudes apt{roots[0],roots[1],roots[2],roots[3],roots[4]};
        const auto fit=catalog.method(method).fit_permille(apt);
        auto result=cultivation::integrate_growth(catalog.stage(stage),{fit,1000,1000},seconds,{static_cast<int>(progress),n,d});
        out[0]=result.state.progress;out[1]=result.state.remainder_numerator;out[2]=result.state.remainder_denominator;
        out[3]=result.elapsed;return 1;
    } catch(const std::exception& e){error=e.what();return 0;}
}
API int gm_training(I score,I work,I seconds,I* out) {
    try {
        duration(seconds);need(out && score>=0 && score<=100 && work>=0 &&
            (score==100?work==0:work<point_seconds(score)));
        while(score<100 && seconds>=point_seconds(score)-work) {
            seconds-=point_seconds(score)-work;++score;work=0;
        }
        out[0]=score;out[1]=score==100?0:work+seconds;return 1;
    } catch(const std::exception& e){error=e.what();return 0;}
}
API int gm_breath(I mana,I capacity,I score,I remainder,I seconds,I* out) {
    try {
        duration(seconds);constexpr I denominator=10000*3600;
        need(out && capacity>0 && capacity<=100000 && mana>=0 && mana<=capacity &&
             remainder>=0 && remainder<denominator && (score==30 || score==60 || score==80));
        const I rate=score==30?100:score==60?125:150;
        const I total=remainder+capacity*rate*seconds;
        out[0]=std::min(capacity,mana+total/denominator);
        out[1]=out[0]==capacity?0:total%denominator;return 1;
    } catch(const std::exception& e){error=e.what();return 0;}
}
