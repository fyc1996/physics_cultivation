#include "engine.hpp"
#include <cstdlib>
#include <iostream>
#include <new>

namespace { long fail_after=-1; }
void* operator new(std::size_t size) {
    if(fail_after==0)throw std::bad_alloc();
    if(fail_after>0)--fail_after;
    if(void* p=std::malloc(size?size:1))return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept {std::free(p);}
void* operator new[](std::size_t size) {return ::operator new(size);}
void operator delete[](void* p) noexcept {::operator delete(p);}
void operator delete(void* p,std::size_t) noexcept {::operator delete(p);}
void operator delete[](void* p,std::size_t) noexcept {::operator delete(p);}

int main() {
    int failures=0,successes=0;
    for(int scenario=0;scenario<4;++scenario) {
        shared::World source(4,7,1);
        shared::Request old;old.actor=1;old.verb="wait";old.quantity=3600;
        source.command("old-receipt",old);source.advance(3600);source.seal_history();
        shared::Request request;request.actor=0;request.verb=scenario==1?"cultivate":"process";
        if(scenario==2) {
            shared::Request growth;growth.actor=0;growth.verb="cultivate";
            source.command("grow-before-seal",growth);source.seal_history();request.verb="cancel";
        }
        const auto saved=source.dump();
        for(long n=0;n<700;++n) {
            shared::World world(4,7,1);world.restore(saved);world.seal_history();
            if(scenario==3) {
                shared::Request extra;extra.actor=2;extra.verb="wait";extra.quantity=3600;
                world.command("hot-suffix",extra);
            }
            const auto before=world.dump(),counts=world.history_counts();
            bool failed=false;
            fail_after=n;
            try {
                if(scenario==3)world.seal_history();
                else world.command("allocation-test",request);
            } catch(const std::bad_alloc&) {failed=true;}
            catch(...) {fail_after=-1;throw;}
            fail_after=-1;
            if(failed) {
                ++failures;
                if(world.dump()!=before || world.history_counts()!=counts) {
                    std::cerr<<"failed rollback scenario="<<scenario<<" allocation="<<n<<'\n';return 10;
                }
                if(!world.command("old-receipt",old).accepted || world.dump()!=before)return 11;
            } else ++successes;
        }
    }
    std::cout<<"cold history allocation rollback PASS failures="<<failures<<" successes="<<successes<<'\n';
    return failures>0 && successes>0?0:12;
}
