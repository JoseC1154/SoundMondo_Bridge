// FILE: experiments/df_host/diagnostic.hpp
#pragma once
#include <atomic>
#include <cmath>
#include <cstring>
#include <type_traits>
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivsthostapplication.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"

namespace df {
using namespace Steinberg;
using namespace Steinberg::Vst;
DECLARE_UID(sine, 0x6C58BC2A,0x4C404D4D,0xB4064C22,0x9DAD3804)
DECLARE_UID(control, 0xBB775064,0x56D14899,0x8859A123,0x953EE17C)
constexpr int rate=48000, block=240, frames=48000;
constexpr ParamID level=1;
inline bool same(const char* a,const char* b) { return !std::memcmp(a,b,16); }

// One COM identity even when the component exposes two interfaces.
static std::atomic<int> live{0};
template<class I, const TUID& id, class... Other>
struct Object : I, Other... {
    std::atomic<uint32> refs{1};
    Object() { ++live; }
    virtual ~Object() { --live; }
    uint32 addRef() override { return ++refs; }
    uint32 release() override {
        auto n=--refs;
        if (!n) delete this;
        return n;
    }
    tresult queryInterface(const TUID iid,void** out) override {
        *out=nullptr;
        if (same(iid,id)||same(iid,FUnknown_iid)) *out=static_cast<I*>(this);
        if constexpr (std::is_base_of_v<IPluginBase,I>)
            if (same(iid,IPluginBase_iid)) *out=static_cast<IPluginBase*>(this);
        if constexpr (sizeof...(Other))
            if (same(iid,IAudioProcessor_iid)) *out=static_cast<IAudioProcessor*>(this);
        if (!*out) return kNoInterface;
        addRef();
        return kResultOk;
    }
};
}
