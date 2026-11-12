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
    shared::World source(4,7,1);
    shared::Request old;old.actor=1;old.verb="wait";old.quantity=3600;
    source.command("old-receipt",old);source.advance(3600);
    const auto saved=source.dump();
    shared::Request request;request.actor=0;request.verb="process";
    const std::string id="allocation-test";
    int failures=0,successes=0;
    for(long n=0;n<1800;++n) {
        shared::World w(4,7,1);w.restore(saved);
        bool failed=false;
        fail_after=n;
        try {w.command(id,request);}
        catch(const std::bad_alloc&) {failed=true;}
        catch(...) {fail_after=-1;throw;}
        fail_after=-1;
        if(failed) {
            ++failures;
            try {
                if(w.dump()!=saved) {std::cerr<<"changed after allocation failure "<<n<<'\n';return 10;}
                if(!w.command("old-receipt",old).accepted || w.dump()!=saved)return 11;
            } catch(...) {std::cerr<<"history lost after allocation failure "<<n<<'\n';return 12;}
        } else ++successes;
    }
    std::cout<<"allocation failures="<<failures<<" successful positions="<<successes<<'\n';
    return failures>0 && successes>0?0:13;
}
